"""Transactional seat locking, segment-overlap validation, booking, and simulated payment services."""

import uuid
from decimal import Decimal

from django.conf import settings
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.bookings.models import (
    Booking,
    BookingSeat,
    BookingStatusHistory,
    PaymentSimulation,
    SeatHold,
)
from apps.fleet.models import Seat
from apps.journeys.models import Journey, JourneyStop


class SeatConflictError(ValidationError):
    status_code = 409


def segments_overlap(b1_order: int, d1_order: int, b2_order: int, d2_order: int) -> bool:
    """Two journey segments overlap if one starts before the other ends and vice versa."""
    return b1_order < d2_order and b2_order < d1_order


def expire_stale_holds(journey: Journey | None = None):
    now = timezone.now()
    qs = SeatHold.objects.filter(is_active=True, expires_at__lte=now)
    if journey is not None:
        qs = qs.filter(journey=journey)
    qs.update(is_active=False)


def validate_journey_stops(journey: Journey, boarding_stop_id: int, destination_stop_id: int):
    try:
        boarding_stop = JourneyStop.objects.select_related("bus_stop").get(
            journey=journey, bus_stop_id=boarding_stop_id
        )
    except JourneyStop.DoesNotExist:
        raise ValidationError({"boarding_stop_id": "Boarding stop is not part of this journey."})

    try:
        destination_stop = JourneyStop.objects.select_related("bus_stop").get(
            journey=journey, bus_stop_id=destination_stop_id
        )
    except JourneyStop.DoesNotExist:
        raise ValidationError({"destination_stop_id": "Destination stop is not part of this journey."})

    if not boarding_stop.is_boarding_point:
        raise ValidationError({"boarding_stop_id": "Selected stop is not allowed for boarding."})
    if not destination_stop.is_dropping_point:
        raise ValidationError({"destination_stop_id": "Selected stop is not allowed for dropping."})
    if boarding_stop.stop_order >= destination_stop.stop_order:
        raise ValidationError("Boarding stop must occur before destination stop on this journey.")

    return boarding_stop, destination_stop


def get_unavailable_seat_ids(
    journey: Journey,
    boarding_stop: JourneyStop,
    destination_stop: JourneyStop,
    exclude_user_id: int | None = None,
) -> dict[int, str]:
    """Return mapping {seat_id: 'BOOKED' | 'HELD'} for overlapping segments."""
    now = timezone.now()
    unavailable: dict[int, str] = {}

    booked = (
        BookingSeat.objects.filter(
            journey=journey,
            is_active=True,
        )
        .exclude(booking__status=Booking.Status.CANCELLED)
        .select_related("booking__boarding_stop", "booking__destination_stop")
    )
    for bs in booked:
        if segments_overlap(
            bs.booking.boarding_stop.stop_order,
            bs.booking.destination_stop.stop_order,
            boarding_stop.stop_order,
            destination_stop.stop_order,
        ):
            unavailable[bs.seat_id] = "BOOKED"

    holds = SeatHold.objects.filter(
        journey=journey,
        is_active=True,
        expires_at__gt=now,
    ).select_related("boarding_stop", "destination_stop")
    for hold in holds:
        if exclude_user_id and hold.user_id == exclude_user_id:
            continue
        if hold.seat_id in unavailable:
            continue
        if segments_overlap(
            hold.boarding_stop.stop_order,
            hold.destination_stop.stop_order,
            boarding_stop.stop_order,
            destination_stop.stop_order,
        ):
            unavailable[hold.seat_id] = "HELD"

    return unavailable


def calculate_segment_fare(journey: Journey, boarding_stop: JourneyStop, destination_stop: JourneyStop) -> Decimal:
    diff = Decimal(destination_stop.fare_from_origin) - Decimal(boarding_stop.fare_from_origin)
    min_fare = (Decimal(journey.base_fare) * Decimal("0.25")).quantize(Decimal("0.01"))
    if diff <= Decimal("0.00"):
        return Decimal(journey.base_fare).quantize(Decimal("0.01"))
    return max(diff, min_fare).quantize(Decimal("0.01"))


@transaction.atomic
def create_seat_hold(
    user,
    journey_id: int,
    seat_ids: list[int],
    boarding_stop_id: int,
    destination_stop_id: int,
):
    try:
        journey = Journey.objects.select_for_update().get(pk=journey_id)
    except Journey.DoesNotExist:
        raise ValidationError({"journey_id": "Selected journey does not exist."})
    if not journey.is_bookable or journey.eligibility_status != Journey.EligibilityStatus.ELIGIBLE:
        raise ValidationError("This journey is not bookable on BusTripAlert.")
    if journey.status in (Journey.Status.COMPLETED, Journey.Status.CANCELLED):
        raise ValidationError("Cannot hold seats for a completed or cancelled journey.")

    boarding_stop, destination_stop = validate_journey_stops(journey, boarding_stop_id, destination_stop_id)
    expire_stale_holds(journey)

    # Release previous active holds by this same user on this journey
    SeatHold.objects.filter(journey=journey, user=user, is_active=True).update(is_active=False)

    seats = list(Seat.objects.filter(bus=journey.bus, id__in=seat_ids, is_active=True))
    if len(seats) != len(set(seat_ids)):
        raise ValidationError({"seat_ids": "One or more selected seats do not exist on this bus."})

    unavailable = get_unavailable_seat_ids(journey, boarding_stop, destination_stop, exclude_user_id=user.id)
    conflicts = [s.seat_number for s in seats if s.id in unavailable]
    if conflicts:
        raise SeatConflictError(
            {"detail": f"Seats already unavailable: {', '.join(conflicts)}.", "conflicts": conflicts}
        )

    hold_token = uuid.uuid4()
    expires_at = timezone.now() + timezone.timedelta(seconds=settings.SEAT_HOLD_DURATION_SECONDS)
    holds = [
        SeatHold(
            journey=journey,
            seat=seat,
            user=user,
            boarding_stop=boarding_stop,
            destination_stop=destination_stop,
            hold_token=hold_token,
            expires_at=expires_at,
            is_active=True,
        )
        for seat in seats
    ]
    SeatHold.objects.bulk_create(holds)
    return hold_token, expires_at, seats


@transaction.atomic
def create_booking_and_simulate_payment(
    customer,
    journey_id: int,
    boarding_stop_id: int,
    destination_stop_id: int,
    passengers: list[dict],
    payment_method: str = PaymentSimulation.Method.SIMULATED_UPI,
    hold_token: str | None = None,
    protection_enabled: bool = True,
    simulate_failure: bool = False,
    is_demo: bool = False,
):
    from apps.notifications.models import Notification
    from apps.protection.models import ProtectionSession

    try:
        journey = Journey.objects.select_for_update().get(pk=journey_id)
    except Journey.DoesNotExist:
        raise ValidationError({"journey_id": "Selected journey does not exist."})
    if not journey.is_bookable or journey.eligibility_status != Journey.EligibilityStatus.ELIGIBLE:
        raise ValidationError("This journey is not bookable on BusTripAlert.")
    if journey.status in (Journey.Status.COMPLETED, Journey.Status.CANCELLED):
        raise ValidationError("Cannot book a completed or cancelled journey.")

    boarding_stop, destination_stop = validate_journey_stops(journey, boarding_stop_id, destination_stop_id)
    expire_stale_holds(journey)

    seat_ids = [p["seat_id"] for p in passengers]
    if len(seat_ids) != len(set(seat_ids)):
        raise ValidationError({"passengers": "Duplicate seat IDs in booking request."})

    seats_by_id = {s.id: s for s in Seat.objects.filter(bus=journey.bus, id__in=seat_ids, is_active=True)}
    if len(seats_by_id) != len(seat_ids):
        raise ValidationError({"passengers": "One or more selected seats are invalid for this bus."})

    # Verify availability excluding only the customer's own valid hold
    unavailable = get_unavailable_seat_ids(journey, boarding_stop, destination_stop, exclude_user_id=customer.id)
    conflicts = [seats_by_id[sid].seat_number for sid in seat_ids if sid in unavailable]
    if conflicts:
        raise SeatConflictError(
            {"detail": f"Double booking prevented: seat(s) {', '.join(conflicts)} unavailable.", "conflicts": conflicts}
        )

    if hold_token:
        valid_holds = SeatHold.objects.filter(
            journey=journey,
            user=customer,
            hold_token=hold_token,
            boarding_stop=boarding_stop,
            destination_stop=destination_stop,
            is_active=True,
            expires_at__gt=timezone.now(),
            seat_id__in=seat_ids,
        ).count()
        if valid_holds != len(seat_ids):
            raise SeatConflictError({"detail": "Seat hold has expired or does not match selected seats and stops."})

    seat_fare = calculate_segment_fare(journey, boarding_stop, destination_stop)
    total_amount = (seat_fare * len(passengers)).quantize(Decimal("0.01"))
    booking_ref = f"BTA-{timezone.now().strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"

    if simulate_failure:
        booking = Booking.objects.create(
            booking_reference=booking_ref,
            customer=customer,
            journey=journey,
            boarding_stop=boarding_stop,
            destination_stop=destination_stop,
            status=Booking.Status.CANCELLED,
            total_amount=total_amount,
            passenger_count=len(passengers),
            protection_enabled=False,
            is_demo=is_demo,
        )
        PaymentSimulation.objects.create(
            booking=booking,
            transaction_reference=f"SIMPAY-{uuid.uuid4().hex[:10].upper()}",
            amount=total_amount,
            payment_method=payment_method,
            status=PaymentSimulation.Status.SIMULATED_FAILED,
            is_simulated=True,
            is_demo=is_demo,
            note="Simulated payment failed (no real money charged).",
        )
        BookingStatusHistory.objects.create(
            booking=booking,
            previous_status="",
            new_status=Booking.Status.CANCELLED,
            changed_by=customer,
            reason="Simulated payment declined",
        )
        return booking

    booking = Booking.objects.create(
        booking_reference=booking_ref,
        customer=customer,
        journey=journey,
        boarding_stop=boarding_stop,
        destination_stop=destination_stop,
        status=Booking.Status.CONFIRMED,
        total_amount=total_amount,
        passenger_count=len(passengers),
        protection_enabled=protection_enabled,
        is_demo=is_demo,
    )

    BookingSeat.objects.bulk_create(
        [
            BookingSeat(
                booking=booking,
                journey=journey,
                seat=seats_by_id[p["seat_id"]],
                passenger_name=p["passenger_name"].strip(),
                passenger_age=p.get("passenger_age"),
                passenger_gender=p.get("passenger_gender", ""),
                seat_fare=seat_fare,
                is_active=True,
            )
            for p in passengers
        ]
    )

    # Clear holds held by this customer on this journey
    SeatHold.objects.filter(journey=journey, user=customer, is_active=True).update(is_active=False)

    PaymentSimulation.objects.create(
        booking=booking,
        transaction_reference=f"SIMPAY-{uuid.uuid4().hex[:10].upper()}",
        amount=total_amount,
        payment_method=payment_method,
        status=PaymentSimulation.Status.SIMULATED_SUCCESS,
        is_simulated=True,
        is_demo=is_demo,
        note="Simulated payment succeeded - no real money processed.",
    )

    BookingStatusHistory.objects.create(
        booking=booking,
        previous_status="",
        new_status=Booking.Status.CONFIRMED,
        changed_by=customer,
        reason="Booking confirmed with simulated payment",
    )

    if protection_enabled:
        ProtectionSession.objects.create(
            booking=booking,
            passenger=customer,
            journey=journey,
            boarding_stop=boarding_stop,
            destination_stop=destination_stop,
            is_demo=is_demo,
        )

    Notification.objects.create(
        recipient=customer,
        event_key=f"booking_confirmed_{booking.id}",
        category=Notification.Category.BOOKING,
        title=f"Booking Confirmed: {booking.booking_reference}",
        body=(
            f"Your seat(s) on {journey.bus.bus_name} ({boarding_stop.bus_stop.name} → "
            f"{destination_stop.bus_stop.name}) are confirmed. Journey Protection is active."
        ),
        metadata={"booking_id": booking.id, "journey_id": journey.id},
        is_demo=is_demo,
    )

    return booking


@transaction.atomic
def cancel_booking(booking: Booking, actor, reason: str = "Cancelled by customer"):
    if booking.status == Booking.Status.CANCELLED:
        raise ValidationError("Booking is already cancelled.")
    if booking.status == Booking.Status.COMPLETED:
        raise ValidationError("Completed journeys cannot be cancelled.")

    prev_status = booking.status
    booking.status = Booking.Status.CANCELLED
    booking.save(update_fields=["status", "updated_at"])

    booking.booked_seats.update(is_active=False)

    PaymentSimulation.objects.filter(
        booking=booking,
        status=PaymentSimulation.Status.SIMULATED_SUCCESS,
    ).update(
        status=PaymentSimulation.Status.SIMULATED_REFUNDED,
        note="Simulated refund processed upon booking cancellation (no real money).",
    )

    if hasattr(booking, "protection_session"):
        ps = booking.protection_session
        ps.boarding_reminders_cancelled = True
        ps.destination_reminders_stopped = True
        ps.save(update_fields=["boarding_reminders_cancelled", "destination_reminders_stopped", "updated_at"])

    BookingStatusHistory.objects.create(
        booking=booking,
        previous_status=prev_status,
        new_status=Booking.Status.CANCELLED,
        changed_by=actor,
        reason=reason,
    )
    return booking
