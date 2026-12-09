import math
from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from apps.bookings.models import Booking
from apps.internal_demo.models import (
    DemoAlertEvent,
    DemoBooking,
    DemoCallSimulation,
    DemoGPSUpdate,
    DemoSessionEvent,
)
from apps.tracking.models import GPSUpdate
from .models import AlertEvent

GPS_MAX_AGE = timedelta(minutes=5)
STOP_RADIUS_METERS = 500
DESTINATION_RADIUS_METERS = 100


def _distance_meters(latitude_a, longitude_a, latitude_b, longitude_b):
    earth_radius_m = 6_371_000
    lat_a, lat_b = math.radians(float(latitude_a)), math.radians(float(latitude_b))
    delta_lat = lat_b - lat_a
    delta_lon = math.radians(float(longitude_b) - float(longitude_a))
    haversine = math.sin(delta_lat / 2) ** 2 + math.cos(lat_a) * math.cos(lat_b) * math.sin(delta_lon / 2) ** 2
    return 2 * earth_radius_m * math.asin(math.sqrt(haversine))


def _record_simulated_events(
    booking, stage, content, created_at, *, event_model=AlertEvent, booking_field="booking",
):
    if booking.alerts_paused or booking.reminders_cancelled_at:
        return
    customer = booking.customer
    channels = (
        (AlertEvent.Channel.VOICE, customer.voice_alerts_enabled),
        (AlertEvent.Channel.SMS, customer.sms_alerts_enabled),
    )
    for channel, enabled in channels:
        if enabled:
            status = event_model.Status.SIMULATED
            if event_model is DemoAlertEvent and channel == AlertEvent.Channel.SMS:
                status = DemoAlertEvent.Status.DELIVERED_SIMULATED
            event, created = event_model.objects.get_or_create(
                **{booking_field: booking},
                stage=stage,
                channel=channel,
                defaults={
                    "status": status,
                    "content": content,
                    "processed_at": created_at,
                },
            )
            if event_model is not DemoAlertEvent:
                continue

            if stage.startswith("boarding:"):
                alert_type = DemoSessionEvent.Type.BOARDING_ALERT
            else:
                alert_type = DemoSessionEvent.Type.DESTINATION_ALERT
            if created:
                DemoSessionEvent.objects.get_or_create(
                    idempotency_key=f"alert:{event.pk}:triggered",
                    defaults={
                        "scenario": booking.scenario,
                        "demo_booking": booking,
                        "event_type": alert_type,
                        "description": f"Simulated {stage.split(':', 1)[0]} alert triggered.",
                        "status": DemoSessionEvent.Status.SIMULATED,
                        "metadata": {
                            "alert_event_id": event.pk,
                            "stage": stage,
                            "channel": channel,
                        },
                    },
                )
            if channel == AlertEvent.Channel.VOICE:
                call, call_created = DemoCallSimulation.objects.get_or_create(
                    alert_event=event,
                    defaults={
                        "status": DemoCallSimulation.Status.RINGING,
                        "voice_language": customer.preferred_voice_language,
                    },
                )
                if call_created:
                    for event_type, suffix, description in (
                        (
                            DemoSessionEvent.Type.CALL_INITIATED,
                            "initiated",
                            "Simulated outbound call initiated.",
                        ),
                        (
                            DemoSessionEvent.Type.CALL_RINGING,
                            "ringing",
                            "Simulated call is ringing for the demo customer.",
                        ),
                    ):
                        DemoSessionEvent.objects.get_or_create(
                            idempotency_key=f"call:{call.pk}:{suffix}",
                            defaults={
                                "scenario": booking.scenario,
                                "demo_booking": booking,
                                "event_type": event_type,
                                "description": description,
                                "status": DemoSessionEvent.Status.SIMULATED,
                                "metadata": {
                                    "call_id": call.pk,
                                    "alert_event_id": event.pk,
                                    "voice_language": call.voice_language,
                                },
                            },
                        )
            elif created:
                for event_type, suffix, description in (
                    (
                        DemoSessionEvent.Type.SMS_CREATED,
                        "created",
                        "Simulated SMS created.",
                    ),
                    (
                        DemoSessionEvent.Type.SMS_DELIVERED,
                        "delivered",
                        "SMS marked delivered in the demo; no message was sent.",
                    ),
                ):
                    DemoSessionEvent.objects.get_or_create(
                        idempotency_key=f"sms:{event.pk}:{suffix}",
                        defaults={
                            "scenario": booking.scenario,
                            "demo_booking": booking,
                            "event_type": event_type,
                            "description": description,
                            "status": DemoSessionEvent.Status.SIMULATED,
                            "metadata": {
                                "alert_event_id": event.pk,
                                "stage": stage,
                                "channel": channel,
                            },
                        },
                    )


def _process_gps_update(update, *, demo=False):
    now = timezone.now()
    age = now - update.recorded_at
    if demo:
        journey = update.scenario.journey
        if update.scenario.status != "running":
            return
        booking_model = DemoBooking
        event_model = DemoAlertEvent
        booking_field = "demo_booking"
        booking_filter = {"scenario": update.scenario}
        confirmed_status = DemoBooking.Status.CONFIRMED
    else:
        journey = update.journey
        if journey.status != "running":
            return
        booking_model = Booking
        event_model = AlertEvent
        booking_field = "booking"
        booking_filter = {"journey": journey}
        confirmed_status = Booking.Status.CONFIRMED
    if age < timedelta(0) or age > GPS_MAX_AGE:
        return

    route_stops = list(
        journey.route.route_stops.filter(
            stop__verified=True,
            stop__latitude__isnull=False,
            stop__longitude__isnull=False,
        ).select_related("stop").order_by("sequence")
    )
    if not route_stops:
        return
    nearest_index, _, nearest_distance = min(
        [
            (
                index,
                route_stop,
                _distance_meters(
                    update.latitude,
                    update.longitude,
                    route_stop.stop.latitude,
                    route_stop.stop.longitude,
                ),
            )
            for index, route_stop in enumerate(route_stops)
        ],
        key=lambda item: item[2],
    )
    near_stop = nearest_distance <= STOP_RADIUS_METERS
    if not near_stop and not demo:
        return
    booking_ids = booking_model.objects.filter(
        **booking_filter,
        status=confirmed_status,
        boarding_stop__isnull=False,
        destination_stop__isnull=False,
    ).values_list("id", flat=True)
    for booking_id in booking_ids:
        with transaction.atomic():
            booking = booking_model.objects.select_for_update().select_related(
                "customer", "boarding_stop", "destination_stop",
            ).get(pk=booking_id)
            if booking.status != confirmed_status:
                continue
            now = timezone.now()
            age = now - update.recorded_at
            if age < timedelta(0) or age > GPS_MAX_AGE:
                continue

            stop_ids = [item.stop_id for item in route_stops]
            try:
                boarding_index = stop_ids.index(booking.boarding_stop_id)
                destination_index = stop_ids.index(booking.destination_stop_id)
            except ValueError:
                continue
            if destination_index <= boarding_index:
                continue
            previous_index = booking.last_processed_stop_index
            if near_stop and not booking.boarding_alerts_stopped and (
                previous_index is None or nearest_index >= previous_index
            ):
                for offset in range(-4, 5):
                    trigger_index = boarding_index + offset
                    crossed = nearest_index >= trigger_index and (
                        previous_index is None or previous_index < trigger_index
                    )
                    if not crossed or trigger_index < 0 or trigger_index >= len(route_stops):
                        continue
                    if offset < 0:
                        content = f"Simulated boarding reminder: your boarding point is {abs(offset)} stops ahead."
                        stage = f"boarding:before:{abs(offset)}"
                    elif offset == 0:
                        content = "Simulated urgent boarding reminder: the bus is at your boarding point."
                        stage = "boarding:at"
                    else:
                        content = f"Simulated boarding reminder: the bus has passed your boarding point by {offset} stop(s)."
                        stage = f"boarding:after:{offset}"
                    _record_simulated_events(
                        booking, stage, content, now,
                        event_model=event_model, booking_field=booking_field,
                    )
                booking.last_processed_stop_index = max(previous_index or 0, nearest_index)

            if (
                not booking.destination_alerts_stopped
                and boarding_index <= nearest_index <= destination_index
                and booking.destination_stop.latitude is not None
                and booking.destination_stop.longitude is not None
            ):
                distance = round(
                    _distance_meters(
                        update.latitude,
                        update.longitude,
                        booking.destination_stop.latitude,
                        booking.destination_stop.longitude,
                    )
                )
                previous_distance = booking.last_destination_distance_m
                stages = (
                    (3000, "destination:3km", "Simulated destination reminder: your destination is within 3 km."),
                    (2000, "destination:2km", "Simulated destination reminder: your destination is within 2 km."),
                    (DESTINATION_RADIUS_METERS, "destination:arrived", "Simulated arrival reminder: the bus is near your selected destination."),
                )
                for threshold, stage, content in stages:
                    if distance <= threshold and (previous_distance is None or previous_distance > threshold):
                        _record_simulated_events(
                            booking, stage, content, now,
                            event_model=event_model, booking_field=booking_field,
                        )
                booking.last_destination_distance_m = min(previous_distance, distance) if previous_distance is not None else distance
            booking.save(update_fields=(
                "last_processed_stop_index", "last_destination_distance_m",
            ))


def process_gps_update(update: GPSUpdate):
    _process_gps_update(update)


def process_demo_gps_update(update: DemoGPSUpdate):
    _process_gps_update(update, demo=True)
