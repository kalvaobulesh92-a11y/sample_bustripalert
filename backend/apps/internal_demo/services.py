"""Internal Demo Control service: smooth route-geometry movement, shared sync, and strict PII isolation."""

from decimal import Decimal
import uuid
from django.db import transaction
from django.db.models import Count
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.accounts.models import User, UserRole
from apps.bookings.models import Booking
from apps.bookings.services import create_booking_and_simulate_payment
from apps.fleet.models import VerificationStatus
from apps.internal_demo.models import DemoEventLog, DemoMovementEvent, DemoSession
from apps.journeys.models import Journey, JourneyStop
from apps.notifications.services import broadcast_to_journey
from apps.protection.models import ProtectionSession
from apps.protection.services import evaluate_journey_protection
from apps.tracking.models import GPSLocation, VehicleTrackingSession
from apps.tracking.services import build_tracking_payload


def get_eligible_demo_journeys():
    return (
        Journey.objects.filter(
            source_provider=Journey.SourceProvider.PRIVATE_OPERATOR,
            is_bookable=True,
            eligibility_status=Journey.EligibilityStatus.ELIGIBLE,
            is_demo_eligible=True,
            bus__is_active=True,
            bus__verification_status=VerificationStatus.VERIFIED,
            operator__is_active=True,
            operator__verification_status=VerificationStatus.VERIFIED,
        )
        .exclude(status=Journey.Status.CANCELLED)
        .select_related("bus", "operator", "route")
        .prefetch_related("stops__bus_stop")
    )


def _interpolate_position(stops: list[JourneyStop], current_order: int, segment_progress: float):
    by_order = {s.stop_order: s for s in stops}
    cur_stop = by_order.get(current_order, stops[0])
    nxt_stop = by_order.get(current_order + 1)

    lat1, lng1 = float(cur_stop.bus_stop.latitude), float(cur_stop.bus_stop.longitude)
    if not nxt_stop or segment_progress <= 0:
        return lat1, lng1, cur_stop, nxt_stop

    lat2, lng2 = float(nxt_stop.bus_stop.latitude), float(nxt_stop.bus_stop.longitude)
    t = max(0.0, min(1.0, segment_progress))
    lat = round(lat1 + (lat2 - lat1) * t, 6)
    lng = round(lng1 + (lng2 - lng1) * t, 6)
    return lat, lng, cur_stop, nxt_stop


def _sync_tracking_from_demo(session: DemoSession, stops: list[JourneyStop]):
    """Push DemoSession position into VehicleTrackingSession and run protection for all passengers."""
    lat, lng, cur_stop, nxt_stop = _interpolate_position(
        stops, session.current_stop_order, float(session.segment_progress)
    )
    session.current_latitude = Decimal(str(lat))
    session.current_longitude = Decimal(str(lng))
    session.save(update_fields=["current_latitude", "current_longitude", "updated_at"])

    total_stops = max(len(stops) - 1, 1)
    effective_idx = (session.current_stop_order - 1) + float(session.segment_progress)
    progress = Decimal(str(round(min(max((effective_idx / total_stops) * 100.0, 0.0), 100.0), 2)))

    now = timezone.now()
    ts, _ = VehicleTrackingSession.objects.select_for_update().get_or_create(journey=session.journey)
    ts.source_type = VehicleTrackingSession.SourceType.DEMO_SIMULATION
    ts.tracking_status = (
        VehicleTrackingSession.TrackingStatus.PAUSED
        if session.status == DemoSession.Status.PAUSED
        else VehicleTrackingSession.TrackingStatus.LIVE
    )
    ts.current_latitude = session.current_latitude
    ts.current_longitude = session.current_longitude
    ts.speed_kmh = Decimal("42.00") * session.speed_multiplier
    ts.current_stop = cur_stop
    ts.next_stop = nxt_stop
    ts.current_stop_order = session.current_stop_order
    ts.progress_percentage = progress
    ts.last_gps_at = now
    ts.is_demo = True
    ts.save()

    GPSLocation.objects.create(
        tracking_session=ts,
        latitude=session.current_latitude,
        longitude=session.current_longitude,
        speed_kmh=ts.speed_kmh,
        source_type=VehicleTrackingSession.SourceType.DEMO_SIMULATION,
        is_valid=True,
        is_demo=True,
        recorded_at=now,
    )

    if session.journey.status == Journey.Status.SCHEDULED:
        session.journey.status = Journey.Status.IN_TRANSIT
        session.journey.save(update_fields=["status", "updated_at"])

    # Evaluate protection for ALL booked passengers on this journey
    evaluate_journey_protection(session.journey)

    broadcast_to_journey(
        session.journey_id,
        {
            "type": "tracking_update",
            "journey_id": session.journey_id,
            "tracking_status": ts.tracking_status,
            "latitude": float(session.current_latitude),
            "longitude": float(session.current_longitude),
            "current_stop_order": session.current_stop_order,
            "current_stop_name": cur_stop.bus_stop.name,
            "next_stop_name": nxt_stop.bus_stop.name if nxt_stop else None,
            "progress_percentage": float(progress),
            "last_gps_at": now.isoformat(),
            "is_demo": True,
        },
    )


@transaction.atomic
def configure_demo_session(
    demo_user,
    journey_id: int,
    boarding_stop_id: int | None = None,
    destination_stop_id: int | None = None,
    designated_customer_id: int | None = None,
    create_demo_booking: bool = True,
):
    eligible = get_eligible_demo_journeys().filter(pk=journey_id).first()
    if not eligible:
        raise ValidationError(
            "Selected journey is not eligible for internal demo. Only verified active private journeys are allowed."
        )

    stops = list(eligible.stops.select_related("bus_stop").order_by("stop_order"))
    if len(stops) < 2:
        raise ValidationError("Journey must have at least 2 ordered stops.")

    b_stop = next((s for s in stops if s.bus_stop_id == boarding_stop_id), stops[0]) if boarding_stop_id else stops[0]
    d_stop = next((s for s in stops if s.bus_stop_id == destination_stop_id), stops[-1]) if destination_stop_id else stops[-1]
    if b_stop.stop_order >= d_stop.stop_order:
        raise ValidationError("Demo boarding stop must precede destination stop.")

    designated_customer = None
    if designated_customer_id:
        designated_customer = User.objects.filter(pk=designated_customer_id, is_active=True).first()
    if not designated_customer:
        designated_customer = User.objects.filter(role=UserRole.CUSTOMER, is_active=True).order_by("id").first()

    # Protect active live production operator GPS from being overwritten by demo
    existing_ts = VehicleTrackingSession.objects.filter(journey=eligible).first()
    if existing_ts and not existing_ts.is_demo and existing_ts.source_type == VehicleTrackingSession.SourceType.OPERATOR_GPS:
        from apps.tracking.services import compute_effective_tracking_status

        if compute_effective_tracking_status(existing_ts) == VehicleTrackingSession.TrackingStatus.LIVE:
            raise ValidationError(
                "This journey currently has an active live production Operator GPS feed. Demo cannot override live production telemetry."
            )

    # End any previous active demo sessions on this journey cleanly
    DemoSession.objects.filter(
        journey=eligible,
        status__in=[DemoSession.Status.CONFIGURED, DemoSession.Status.RUNNING, DemoSession.Status.PAUSED],
    ).update(status=DemoSession.Status.ENDED, ended_at=timezone.now())

    designated_booking = None
    if designated_customer and create_demo_booking:
        existing_booking = (
            Booking.objects.filter(
                customer=designated_customer,
                journey=eligible,
            )
            .exclude(status__in=[Booking.Status.CANCELLED, Booking.Status.COMPLETED])
            .first()
        )
        if existing_booking:
            designated_booking = existing_booking
        else:
            # Find an available seat for the designated demo customer
            from apps.bookings.services import get_unavailable_seat_ids

            unavail = get_unavailable_seat_ids(eligible, b_stop, d_stop)
            free_seat = eligible.bus.seats.filter(is_active=True).exclude(id__in=unavail.keys()).first()
            if free_seat:
                designated_booking = create_booking_and_simulate_payment(
                    customer=designated_customer,
                    journey_id=eligible.id,
                    boarding_stop_id=b_stop.bus_stop_id,
                    destination_stop_id=d_stop.bus_stop_id,
                    passengers=[{"seat_id": free_seat.id, "passenger_name": "Demo Passenger"}],
                    is_demo=True,
                )

    session = DemoSession.objects.create(
        demo_user=demo_user,
        journey=eligible,
        designated_customer=designated_customer,
        designated_booking=designated_booking,
        boarding_stop=b_stop,
        destination_stop=d_stop,
        status=DemoSession.Status.CONFIGURED,
        speed_multiplier=Decimal("1.0"),
        current_stop_order=1,
        segment_progress=Decimal("0.0000"),
        current_latitude=stops[0].bus_stop.latitude,
        current_longitude=stops[0].bus_stop.longitude,
    )
    DemoEventLog.objects.create(
        demo_session=session,
        event_type="CONFIGURED",
        summary=f"Demo session configured for {eligible.bus.bus_name} ({eligible.service_number}).",
    )
    return session


@transaction.atomic
def control_demo_session(session: DemoSession, action: str, speed_multiplier: float | None = None):
    action = action.upper()
    stops = list(session.journey.stops.select_related("bus_stop").order_by("stop_order"))
    max_order = stops[-1].stop_order

    if action == "SET_SPEED":
        if speed_multiplier is None or not (0.5 <= float(speed_multiplier) <= 5.0):
            raise ValidationError({"speed_multiplier": "Speed multiplier must be between 0.5 and 5.0."})
        session.speed_multiplier = Decimal(str(round(float(speed_multiplier), 1)))
        session.save(update_fields=["speed_multiplier", "updated_at"])
        DemoEventLog.objects.create(
            demo_session=session,
            event_type="SPEED_CHANGED",
            summary=f"Simulation speed set to {session.speed_multiplier}x.",
        )
        return session

    if session.status == DemoSession.Status.ENDED and action != "START":
        raise ValidationError("Demo session has already ended. Please configure or start a session.")

    prev_order = session.current_stop_order

    if action == "START":
        session.status = DemoSession.Status.RUNNING
        session.started_at = timezone.now()
        session.current_stop_order = stops[0].stop_order
        session.segment_progress = Decimal("0.0000")
        session.save()
        _sync_tracking_from_demo(session, stops)
        DemoMovementEvent.objects.create(
            demo_session=session,
            action=DemoMovementEvent.Action.START,
            from_stop_order=prev_order,
            to_stop_order=session.current_stop_order,
            latitude=session.current_latitude,
            longitude=session.current_longitude,
        )
        DemoEventLog.objects.create(
            demo_session=session,
            event_type="BUS_STARTED",
            summary=f"Bus started at {stops[0].bus_stop.name}.",
        )

    elif action == "STEP":
        if session.status != DemoSession.Status.RUNNING:
            raise ValidationError("Bus must be RUNNING to step along route.")
        if session.current_stop_order >= max_order:
            return session
        step_inc = Decimal("0.2500") * session.speed_multiplier
        new_prog = session.segment_progress + step_inc
        if new_prog >= Decimal("1.0000"):
            session.current_stop_order = min(session.current_stop_order + 1, max_order)
            session.segment_progress = Decimal("0.0000")
        else:
            session.segment_progress = new_prog
        session.save()
        _sync_tracking_from_demo(session, stops)
        DemoMovementEvent.objects.create(
            demo_session=session,
            action=DemoMovementEvent.Action.STEP,
            from_stop_order=prev_order,
            to_stop_order=session.current_stop_order,
            latitude=session.current_latitude,
            longitude=session.current_longitude,
        )
        if session.current_stop_order != prev_order:
            cur_stop = next(s for s in stops if s.stop_order == session.current_stop_order)
            DemoEventLog.objects.create(
                demo_session=session,
                event_type="STOP_ARRIVED",
                summary=f"Bus arrived at stop #{cur_stop.stop_order}: {cur_stop.bus_stop.name}.",
            )

    elif action == "NEXT_STOP":
        if session.status == DemoSession.Status.CONFIGURED:
            session.status = DemoSession.Status.RUNNING
            session.started_at = timezone.now()
        if session.current_stop_order < max_order:
            session.current_stop_order += 1
        session.segment_progress = Decimal("0.0000")
        session.save()
        _sync_tracking_from_demo(session, stops)
        DemoMovementEvent.objects.create(
            demo_session=session,
            action=DemoMovementEvent.Action.NEXT_STOP,
            from_stop_order=prev_order,
            to_stop_order=session.current_stop_order,
            latitude=session.current_latitude,
            longitude=session.current_longitude,
        )
        cur_stop = next(s for s in stops if s.stop_order == session.current_stop_order)
        DemoEventLog.objects.create(
            demo_session=session,
            event_type="NEXT_STOP",
            summary=f"Advanced to stop #{cur_stop.stop_order}: {cur_stop.bus_stop.name}.",
        )
        # If bus reached final journey endpoint and no unfinished production bookings remain, mark journey COMPLETED
        if session.current_stop_order >= max_order:
            has_unfinished_prod = Booking.objects.filter(
                journey=session.journey,
                is_demo=False,
            ).exclude(status__in=[Booking.Status.CANCELLED, Booking.Status.COMPLETED]).exists()
            if not has_unfinished_prod:
                session.journey.status = Journey.Status.COMPLETED
                session.journey.save(update_fields=["status", "updated_at"])
            VehicleTrackingSession.objects.filter(journey=session.journey).update(
                tracking_status=VehicleTrackingSession.TrackingStatus.COMPLETED
            )

    elif action == "PREVIOUS_STOP":
        session.current_stop_order = max(stops[0].stop_order, session.current_stop_order - 1)
        session.segment_progress = Decimal("0.0000")
        session.save()
        _sync_tracking_from_demo(session, stops)
        DemoMovementEvent.objects.create(
            demo_session=session,
            action=DemoMovementEvent.Action.PREVIOUS_STOP,
            from_stop_order=prev_order,
            to_stop_order=session.current_stop_order,
            latitude=session.current_latitude,
            longitude=session.current_longitude,
        )
        DemoEventLog.objects.create(
            demo_session=session,
            event_type="PREVIOUS_STOP",
            summary=f"Moved back to stop #{session.current_stop_order}.",
        )

    elif action == "PAUSE":
        session.status = DemoSession.Status.PAUSED
        session.save(update_fields=["status", "updated_at"])
        VehicleTrackingSession.objects.filter(journey=session.journey).update(
            tracking_status=VehicleTrackingSession.TrackingStatus.PAUSED
        )
        DemoMovementEvent.objects.create(demo_session=session, action=DemoMovementEvent.Action.PAUSE)
        DemoEventLog.objects.create(demo_session=session, event_type="PAUSED", summary="Demo simulation paused.")

    elif action == "RESUME":
        session.status = DemoSession.Status.RUNNING
        session.save(update_fields=["status", "updated_at"])
        _sync_tracking_from_demo(session, stops)
        DemoMovementEvent.objects.create(demo_session=session, action=DemoMovementEvent.Action.RESUME)
        DemoEventLog.objects.create(demo_session=session, event_type="RESUMED", summary="Demo simulation resumed.")

    elif action == "END":
        # Ending early must NOT falsely mark unfinished passenger journeys as COMPLETED!
        session.status = DemoSession.Status.ENDED
        session.ended_at = timezone.now()
        session.save(update_fields=["status", "ended_at", "updated_at"])
        reached_final = session.current_stop_order >= max_order
        VehicleTrackingSession.objects.filter(journey=session.journey).update(
            tracking_status=(
                VehicleTrackingSession.TrackingStatus.COMPLETED
                if reached_final
                else VehicleTrackingSession.TrackingStatus.PAUSED
            )
        )
        DemoMovementEvent.objects.create(demo_session=session, action=DemoMovementEvent.Action.END)
        DemoEventLog.objects.create(
            demo_session=session,
            event_type="ENDED",
            summary=(
                "Demo ended at final destination."
                if reached_final
                else "Demo ended early — unfinished passenger journeys remain active/unfinished."
            ),
        )
    else:
        raise ValidationError({"action": f"Unsupported demo action '{action}'."})

    return session


def serialize_demo_session(session: DemoSession) -> dict:
    """Serialize DemoSession with map payload and strictly anonymized aggregate passenger stats (NO PII)."""
    tracking_payload = build_tracking_payload(session.journey, user=None)
    prot_qs = ProtectionSession.objects.filter(journey=session.journey)
    boarding_counts = list(prot_qs.values("boarding_status").annotate(count=Count("id")))
    dest_counts = list(prot_qs.values("destination_status").annotate(count=Count("id")))

    return {
        "id": session.id,
        "status": session.status,
        "speed_multiplier": float(session.speed_multiplier),
        "current_stop_order": session.current_stop_order,
        "segment_progress": float(session.segment_progress),
        "current_latitude": float(session.current_latitude) if session.current_latitude is not None else None,
        "current_longitude": float(session.current_longitude) if session.current_longitude is not None else None,
        "journey": {
            "id": session.journey.id,
            "journey_name": session.journey.journey_name,
            "service_number": session.journey.service_number,
            "bus_name": session.journey.bus.bus_name,
            "bus_number": session.journey.bus.bus_number,
            "status": session.journey.status,
        },
        "boarding_point": {
            "bus_stop_id": session.boarding_stop.bus_stop_id,
            "name": session.boarding_stop.bus_stop.name,
            "stop_order": session.boarding_stop.stop_order,
            "latitude": float(session.boarding_stop.bus_stop.latitude),
            "longitude": float(session.boarding_stop.bus_stop.longitude),
        }
        if session.boarding_stop
        else None,
        "destination_point": {
            "bus_stop_id": session.destination_stop.bus_stop_id,
            "name": session.destination_stop.bus_stop.name,
            "stop_order": session.destination_stop.stop_order,
            "latitude": float(session.destination_stop.bus_stop.latitude),
            "longitude": float(session.destination_stop.bus_stop.longitude),
        }
        if session.destination_stop
        else None,
        "tracking": tracking_payload,
        "anonymized_passenger_stats": {
            "total_protected_bookings": prot_qs.count(),
            "boarding_status_breakdown": boarding_counts,
            "destination_status_breakdown": dest_counts,
            "privacy_notice": "Customer names, phone numbers, emails, calls, and SMS remain strictly private to each passenger.",
        },
        "event_logs": [
            {
                "id": ev.id,
                "event_type": ev.event_type,
                "summary": ev.summary,
                "created_at": ev.created_at,
            }
            for ev in session.event_logs.all()[:25]
        ],
        "started_at": session.started_at,
        "ended_at": session.ended_at,
        "created_at": session.created_at,
    }
