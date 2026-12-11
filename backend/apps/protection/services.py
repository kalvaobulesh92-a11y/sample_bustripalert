"""Centralized, backend-driven, idempotent Journey Protection Engine."""

import uuid
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.bookings.models import Booking, BookingStatusHistory
from apps.journeys.models import Journey
from apps.notifications.models import Notification, SimulatedCall, SimulatedSMS
from apps.notifications.services import broadcast_to_user, format_stage_message
from apps.protection.models import AlertDispatchLog, PassengerResponse, ProtectionSession
from apps.support.models import SupportMessage, SupportRequest
from apps.tracking.models import VehicleTrackingSession
from apps.tracking.services import compute_effective_tracking_status, haversine_km


BOARDING_STAGE_MAP = {
    -4: ("B_MINUS_4", "4 stops before boarding stop"),
    -3: ("B_MINUS_3", "3 stops before boarding stop"),
    -2: ("B_MINUS_2", "2 stops before boarding stop"),
    -1: ("B_MINUS_1", "1 stop before boarding stop"),
    0: ("B_AT_STOP", "Bus arrived at boarding stop"),
    1: ("B_PLUS_1", "1 stop past boarding stop"),
    2: ("B_PLUS_2", "2 stops past boarding stop"),
    3: ("B_PLUS_3", "3 stops past boarding stop"),
    4: ("B_PLUS_4", "4 stops past boarding stop"),
}


def _dispatch_stage_alert(
    ps: ProtectionSession,
    category: str,
    stage_code: str,
    stop_name: str,
    trigger_reason: str,
):
    """Idempotently dispatch at most 1 simulated call + 1 simulated SMS per stage."""
    if category == AlertDispatchLog.Category.BOARDING:
        if ps.boarding_calls_sent >= 9 and ps.boarding_sms_sent >= 9:
            return
    else:
        if ps.destination_calls_sent >= 3 and ps.destination_sms_sent >= 3:
            return

    try:
        with transaction.atomic():
            log, created = AlertDispatchLog.objects.get_or_create(
                protection_session=ps,
                alert_category=category,
                stage_code=stage_code,
                defaults={"is_demo": ps.is_demo},
            )
            if not created:
                return
    except IntegrityError:
        return

    lang = ps.passenger.preferred_voice_language or "en"
    bus_label = f"{ps.journey.bus.bus_name} ({ps.journey.bus.bus_number})"
    script = format_stage_message(lang, stage_code, bus_label, stop_name)

    prefs = getattr(ps.passenger, "preferences", None)
    allow_call = prefs.call_alerts_enabled if prefs else True
    allow_sms = prefs.sms_alerts_enabled if prefs else True

    call_obj = None
    sms_obj = None

    if allow_call:
        if (category == AlertDispatchLog.Category.BOARDING and ps.boarding_calls_sent < 9) or (
            category == AlertDispatchLog.Category.DESTINATION and ps.destination_calls_sent < 3
        ):
            call_obj = SimulatedCall.objects.create(
                recipient=ps.passenger,
                protection_session=ps,
                stage_code=stage_code,
                language=lang,
                script_text=script,
                status=SimulatedCall.Status.RINGING,
                is_simulated=True,
                is_demo=ps.is_demo,
            )
            log.call_dispatched = True
            if category == AlertDispatchLog.Category.BOARDING:
                ps.boarding_calls_sent += 1
            else:
                ps.destination_calls_sent += 1

    if allow_sms:
        if (category == AlertDispatchLog.Category.BOARDING and ps.boarding_sms_sent < 9) or (
            category == AlertDispatchLog.Category.DESTINATION and ps.destination_sms_sent < 3
        ):
            sms_obj = SimulatedSMS.objects.create(
                recipient=ps.passenger,
                protection_session=ps,
                stage_code=stage_code,
                language=lang,
                message_content=script,
                trigger_reason=trigger_reason,
                delivery_status=SimulatedSMS.DeliveryStatus.SIMULATED_DELIVERED,
                is_simulated=True,
                is_demo=ps.is_demo,
            )
            log.sms_dispatched = True
            if category == AlertDispatchLog.Category.BOARDING:
                ps.boarding_sms_sent += 1
            else:
                ps.destination_sms_sent += 1

    log.save(update_fields=["call_dispatched", "sms_dispatched"])
    ps.save(
        update_fields=[
            "boarding_calls_sent",
            "boarding_sms_sent",
            "destination_calls_sent",
            "destination_sms_sent",
            "updated_at",
        ]
    )

    notif_cat = (
        Notification.Category.BOARDING_ALERT
        if category == AlertDispatchLog.Category.BOARDING
        else Notification.Category.DESTINATION_ALERT
    )
    Notification.objects.create(
        recipient=ps.passenger,
        event_key=f"prot_{ps.id}_{category}_{stage_code}",
        category=notif_cat,
        title=f"{category.title()} Alert: {trigger_reason}",
        body=script,
        metadata={
            "protection_session_id": ps.id,
            "booking_id": ps.booking_id,
            "journey_id": ps.journey_id,
            "stage_code": stage_code,
            "call_id": call_obj.id if call_obj else None,
            "sms_id": sms_obj.id if sms_obj else None,
        },
        is_demo=ps.is_demo,
    )

    broadcast_to_user(
        ps.passenger_id,
        {
            "type": "protection_alert",
            "protection_session_id": ps.id,
            "booking_id": ps.booking_id,
            "journey_id": ps.journey_id,
            "category": category,
            "stage_code": stage_code,
            "script": script,
            "language": lang,
            "call_id": call_obj.id if call_obj else None,
            "sms_id": sms_obj.id if sms_obj else None,
            "is_demo": ps.is_demo,
        },
    )


def evaluate_journey_protection(journey: Journey):
    """Evaluate boarding and destination protection for every active passenger on journey."""
    tracking = VehicleTrackingSession.objects.filter(journey=journey).first()
    if not tracking:
        return

    effective_status = compute_effective_tracking_status(tracking)
    current_order = tracking.current_stop_order
    if current_order <= 0:
        return

    sessions = (
        ProtectionSession.objects.filter(journey=journey)
        .exclude(destination_status=ProtectionSession.DestinationStatus.COMPLETED)
        .exclude(booking__status__in=[Booking.Status.CANCELLED, Booking.Status.COMPLETED])
        .select_related(
            "booking",
            "passenger",
            "passenger__preferences",
            "boarding_stop__bus_stop",
            "destination_stop__bus_stop",
            "journey__bus",
        )
    )

    for ps in sessions:
        _evaluate_single_session(ps, tracking, effective_status, current_order)


def _evaluate_single_session(
    ps: ProtectionSession,
    tracking: VehicleTrackingSession,
    effective_status: str,
    current_order: int,
):
    boarding_order = ps.boarding_stop.stop_order
    dest_order = ps.destination_stop.stop_order

    # 1. Boarding protection
    boarding_terminal = {
        ProtectionSession.BoardingStatus.BOARDED,
        ProtectionSession.BoardingStatus.MISSED_ASSISTANCE,
        ProtectionSession.BoardingStatus.REMINDERS_CANCELLED,
        ProtectionSession.BoardingStatus.BOUNDARY_EXITED,
    }
    if not ps.is_paused and not ps.boarding_reminders_cancelled and ps.boarding_status not in boarding_terminal:
        diff = current_order - boarding_order
        if diff in BOARDING_STAGE_MAP:
            stage_code, reason = BOARDING_STAGE_MAP[diff]
            if diff < 0:
                ps.boarding_status = ProtectionSession.BoardingStatus.BOARDING_SOON
            elif diff == 0 and ps.boarding_status != ProtectionSession.BoardingStatus.GRACE_ACTIVE:
                ps.boarding_status = ProtectionSession.BoardingStatus.AT_BOARDING_STOP
            ps.save(update_fields=["boarding_status", "updated_at"])
            _dispatch_stage_alert(
                ps=ps,
                category=AlertDispatchLog.Category.BOARDING,
                stage_code=stage_code,
                stop_name=ps.boarding_stop.bus_stop.name,
                trigger_reason=reason,
            )
        elif diff > 4:
            # Boundary-exit rule: stop boarding alerts without auto-marking missed or cancelling booking
            ps.boarding_status = ProtectionSession.BoardingStatus.BOUNDARY_EXITED
            ps.save(update_fields=["boarding_status", "updated_at"])

    # 2. Destination protection
    if ps.boarding_status == ProtectionSession.BoardingStatus.MISSED_ASSISTANCE:
        return
    if current_order < boarding_order:
        return
    if ps.destination_status == ProtectionSession.DestinationStatus.COMPLETED:
        return

    # Never generate production destination alerts from stale/unavailable GPS
    gps_usable = ps.is_demo or (effective_status == VehicleTrackingSession.TrackingStatus.LIVE)
    if not gps_usable:
        return

    if current_order >= dest_order:
        if not ps.is_paused and not ps.destination_reminders_stopped and ps.destination_status != ProtectionSession.DestinationStatus.CONFIRMED_ALIGHTED:
            _dispatch_stage_alert(
                ps=ps,
                category=AlertDispatchLog.Category.DESTINATION,
                stage_code="D_AT_STOP",
                stop_name=ps.destination_stop.bus_stop.name,
                trigger_reason="Arrived at destination stop",
            )
        ps.destination_status = ProtectionSession.DestinationStatus.COMPLETED
        ps.completed_at = timezone.now()
        ps.save(update_fields=["destination_status", "completed_at", "updated_at"])

        if ps.booking.status in (Booking.Status.CONFIRMED, Booking.Status.BOARDED):
            prev = ps.booking.status
            ps.booking.status = Booking.Status.COMPLETED
            ps.booking.save(update_fields=["status", "updated_at"])
            BookingStatusHistory.objects.create(
                booking=ps.booking,
                previous_status=prev,
                new_status=Booking.Status.COMPLETED,
                reason=f"Bus reached passenger destination: {ps.destination_stop.bus_stop.name}",
            )
            Notification.objects.create(
                recipient=ps.passenger,
                event_key=f"journey_completed_{ps.booking_id}",
                category=Notification.Category.DESTINATION_ALERT,
                title=f"Journey Completed at {ps.destination_stop.bus_stop.name}",
                body=f"Your booking {ps.booking.booking_reference} has completed safely at {ps.destination_stop.bus_stop.name}.",
                metadata={"booking_id": ps.booking_id, "journey_id": ps.journey_id},
                is_demo=ps.is_demo,
            )
            broadcast_to_user(
                ps.passenger_id,
                {
                    "type": "journey_completed",
                    "booking_id": ps.booking_id,
                    "journey_id": ps.journey_id,
                    "destination_stop": ps.destination_stop.bus_stop.name,
                    "is_demo": ps.is_demo,
                },
            )
        return

    # Distance-based 3km and 2km destination alerts prior to destination stop
    if tracking.current_latitude is None or tracking.current_longitude is None:
        return
    if ps.is_paused or ps.destination_reminders_stopped or ps.destination_status == ProtectionSession.DestinationStatus.CONFIRMED_ALIGHTED:
        return

    dist_km = haversine_km(
        float(tracking.current_latitude),
        float(tracking.current_longitude),
        float(ps.destination_stop.bus_stop.latitude),
        float(ps.destination_stop.bus_stop.longitude),
    )

    if dist_km <= 2.0:
        ps.destination_status = ProtectionSession.DestinationStatus.APPROACHING_2KM
        ps.save(update_fields=["destination_status", "updated_at"])
        _dispatch_stage_alert(
            ps=ps,
            category=AlertDispatchLog.Category.DESTINATION,
            stage_code="D_2KM",
            stop_name=ps.destination_stop.bus_stop.name,
            trigger_reason="Within 2 km of destination",
        )
    elif dist_km <= 3.0:
        if ps.destination_status == ProtectionSession.DestinationStatus.NOT_STARTED:
            ps.destination_status = ProtectionSession.DestinationStatus.APPROACHING_3KM
            ps.save(update_fields=["destination_status", "updated_at"])
        _dispatch_stage_alert(
            ps=ps,
            category=AlertDispatchLog.Category.DESTINATION,
            stage_code="D_3KM",
            stop_name=ps.destination_stop.bus_stop.name,
            trigger_reason="Within 3 km of destination",
        )


@transaction.atomic
def handle_passenger_response(
    protection_session: ProtectionSession,
    passenger,
    action: str,
    channel: str = PassengerResponse.Channel.CLICK_ACTION,
    raw_text: str = "",
):
    """Apply passenger protection action cleanly according to Phase 11 rules."""
    if protection_session.passenger_id != passenger.id:
        raise ValidationError("You can only respond to your own protection session.")

    if action not in PassengerResponse.Action.values:
        raise ValidationError({"action": f"Unsupported passenger action '{action}'."})

    system_note = ""
    booking = protection_session.booking

    if action == PassengerResponse.Action.I_AM_IN_THE_BUS:
        protection_session.boarding_status = ProtectionSession.BoardingStatus.BOARDED
        protection_session.boarding_reminders_cancelled = True
        protection_session.is_paused = False
        protection_session.save(update_fields=["boarding_status", "boarding_reminders_cancelled", "is_paused", "updated_at"])
        if booking.status == Booking.Status.CONFIRMED:
            booking.status = Booking.Status.BOARDED
            booking.save(update_fields=["status", "updated_at"])
            BookingStatusHistory.objects.create(
                booking=booking,
                previous_status=Booking.Status.CONFIRMED,
                new_status=Booking.Status.BOARDED,
                changed_by=passenger,
                reason="Passenger confirmed boarding (I AM IN THE BUS)",
            )
        system_note = "Boarding confirmed. Boarding alerts stopped; destination protection remains active."

    elif action == PassengerResponse.Action.I_AM_COMING:
        protection_session.boarding_status = ProtectionSession.BoardingStatus.GRACE_ACTIVE
        protection_session.grace_until_stop_order = protection_session.boarding_stop.stop_order + 1
        protection_session.save(update_fields=["boarding_status", "grace_until_stop_order", "updated_at"])
        system_note = (
            "Controlled grace alert recorded. Note: BusTripAlert cannot promise or guarantee that the bus will wait; "
            "please reach the boarding point safely as soon as possible."
        )

    elif action == PassengerResponse.Action.I_MISSED_THE_BUS:
        protection_session.boarding_status = ProtectionSession.BoardingStatus.MISSED_ASSISTANCE
        protection_session.boarding_reminders_cancelled = True
        protection_session.save(update_fields=["boarding_status", "boarding_reminders_cancelled", "updated_at"])
        if booking.status in (Booking.Status.CONFIRMED, Booking.Status.BOARDED):
            prev = booking.status
            booking.status = Booking.Status.ASSISTANCE_REQUESTED
            booking.save(update_fields=["status", "updated_at"])
            BookingStatusHistory.objects.create(
                booking=booking,
                previous_status=prev,
                new_status=Booking.Status.ASSISTANCE_REQUESTED,
                changed_by=passenger,
                reason="Passenger reported missed bus — support assistance initiated (booking not cancelled).",
            )
        ticket = SupportRequest.objects.create(
            ticket_number=f"BTA-SUP-{uuid.uuid4().hex[:6].upper()}",
            user=passenger,
            booking=booking,
            journey=protection_session.journey,
            category=SupportRequest.Category.MISSED_BUS,
            subject=f"Missed Bus Assistance: {booking.booking_reference}",
            status=SupportRequest.Status.OPEN,
            priority=SupportRequest.Priority.URGENT,
            is_demo=protection_session.is_demo,
        )
        SupportMessage.objects.create(
            support_request=ticket,
            sender=passenger,
            message=raw_text or f"Passenger tapped I MISSED THE BUS for {booking.booking_reference}.",
            is_staff_reply=False,
        )
        system_note = f"Missed bus assistance initiated (Ticket {ticket.ticket_number}). Your booking was not silently cancelled."

    elif action == PassengerResponse.Action.CANCEL_REMINDERS:
        protection_session.boarding_status = ProtectionSession.BoardingStatus.REMINDERS_CANCELLED
        protection_session.boarding_reminders_cancelled = True
        protection_session.destination_reminders_stopped = True
        protection_session.save(
            update_fields=["boarding_status", "boarding_reminders_cancelled", "destination_reminders_stopped", "updated_at"]
        )
        system_note = "Protection reminders cancelled as requested."

    elif action == PassengerResponse.Action.PAUSE_ALERTS:
        protection_session.is_paused = True
        if protection_session.boarding_status not in (
            ProtectionSession.BoardingStatus.BOARDED,
            ProtectionSession.BoardingStatus.MISSED_ASSISTANCE,
        ):
            protection_session.boarding_status = ProtectionSession.BoardingStatus.PAUSED
        protection_session.save(update_fields=["is_paused", "boarding_status", "updated_at"])
        system_note = "Protection alerts paused. You can resume anytime."

    elif action == PassengerResponse.Action.RESUME_ALERTS:
        protection_session.is_paused = False
        if protection_session.boarding_status == ProtectionSession.BoardingStatus.PAUSED:
            protection_session.boarding_status = ProtectionSession.BoardingStatus.WAITING
        protection_session.save(update_fields=["is_paused", "boarding_status", "updated_at"])
        system_note = "Protection alerts resumed."

    elif action == PassengerResponse.Action.HUMAN_SUPPORT:
        ticket = SupportRequest.objects.create(
            ticket_number=f"BTA-SUP-{uuid.uuid4().hex[:6].upper()}",
            user=passenger,
            booking=booking,
            journey=protection_session.journey,
            category=SupportRequest.Category.BOARDING_HELP,
            subject=f"Human Support Request: {booking.booking_reference}",
            status=SupportRequest.Status.OPEN,
            priority=SupportRequest.Priority.HIGH,
            is_demo=protection_session.is_demo,
        )
        SupportMessage.objects.create(
            support_request=ticket,
            sender=passenger,
            message=raw_text or "Passenger requested human travel assistance from protection screen.",
            is_staff_reply=False,
        )
        system_note = f"Support ticket {ticket.ticket_number} created for human assistance."

    elif action == PassengerResponse.Action.CONFIRM_DESTINATION_ALIGHT:
        protection_session.destination_status = ProtectionSession.DestinationStatus.CONFIRMED_ALIGHTED
        protection_session.destination_reminders_stopped = True
        protection_session.save(
            update_fields=["destination_status", "destination_reminders_stopped", "updated_at"]
        )
        system_note = "Destination alighting confirmed. Destination alerts stopped."

    response = PassengerResponse.objects.create(
        protection_session=protection_session,
        passenger=passenger,
        action=action,
        response_channel=channel,
        raw_text=raw_text,
        system_note=system_note,
        is_demo=protection_session.is_demo,
    )
    return response, protection_session


def interpret_assistant_text(text: str) -> str | None:
    """Map free-text or voice transcript across supported languages to a deterministic protection action."""
    t = text.strip().lower()
    if any(k in t for k in ["in the bus", "boarded", "inside bus", "బస్సులో", "बस में", "بس میں"]):
        return PassengerResponse.Action.I_AM_IN_THE_BUS
    if any(k in t for k in ["coming", "on my way", "on the way", "వస్తున్నా", "आ रहा", "آ رہا"]):
        return PassengerResponse.Action.I_AM_COMING
    if any(k in t for k in ["missed", "left me", "మిస్", "छूट", "چھوٹ"]):
        return PassengerResponse.Action.I_MISSED_THE_BUS
    if any(k in t for k in ["cancel reminder", "stop reminder", "stop alert"]):
        return PassengerResponse.Action.CANCEL_REMINDERS
    if any(k in t for k in ["pause", "mute"]):
        return PassengerResponse.Action.PAUSE_ALERTS
    if any(k in t for k in ["resume", "unpause"]):
        return PassengerResponse.Action.RESUME_ALERTS
    if any(k in t for k in ["human", "support", "agent", "help"]):
        return PassengerResponse.Action.HUMAN_SUPPORT
    if any(k in t for k in ["alighted", "got off", "reached destination", "arrived"]):
        return PassengerResponse.Action.CONFIRM_DESTINATION_ALIGHT
    return None
