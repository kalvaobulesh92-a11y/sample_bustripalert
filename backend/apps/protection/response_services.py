from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.bookings.models import Booking
from .models import AlertEvent, PassengerResponse


ACTION_MESSAGES = {
    PassengerResponse.Action.ON_BUS: "Boarding reminders stopped. Your response was recorded.",
    PassengerResponse.Action.COMING: "Your response was recorded. The bus may not wait, so reach your boarding point as soon as possible.",
    PassengerResponse.Action.MISSED_BUS: "Your response was recorded. Your ticket has not been cancelled; contact support for missed-bus assistance.",
    PassengerResponse.Action.PAUSE_ALERTS: "Journey alerts are paused until you choose another response.",
    PassengerResponse.Action.RESUME_ALERTS: "Journey alerts have resumed.",
    PassengerResponse.Action.CANCEL_REMINDERS: "Journey reminders were cancelled.",
    PassengerResponse.Action.ARRIVED: "Arrival confirmed. Destination reminders stopped.",
    PassengerResponse.Action.HUMAN_SUPPORT: "Your request for human support was recorded. A support agent has not yet been assigned.",
}


@transaction.atomic
def record_passenger_response(*, booking_id, customer, action):
    try:
        booking = Booking.objects.select_for_update().get(pk=booking_id, customer=customer)
    except Booking.DoesNotExist as error:
        from rest_framework.exceptions import NotFound
        raise NotFound("Booking not found.") from error

    if booking.status != Booking.Status.CONFIRMED:
        raise ValidationError("Passenger responses are available only for confirmed bookings.")
    if (
        action == PassengerResponse.Action.RESUME_ALERTS
        and booking.reminders_cancelled_at is not None
    ):
        raise ValidationError("Cancelled reminders cannot be resumed.")

    response = PassengerResponse.objects.create(booking=booking, action=action)
    cancelled_events = AlertEvent.objects.filter(
        booking=booking,
        status=AlertEvent.Status.QUEUED,
    )

    if action == PassengerResponse.Action.ON_BUS:
        booking.boarding_alerts_stopped = True
        cancelled_events.filter(stage__startswith="boarding:").update(status=AlertEvent.Status.CANCELLED)
    elif action == PassengerResponse.Action.ARRIVED:
        booking.destination_alerts_stopped = True
        cancelled_events.filter(stage__startswith="destination:").update(status=AlertEvent.Status.CANCELLED)
    elif action == PassengerResponse.Action.PAUSE_ALERTS:
        booking.alerts_paused = True
        cancelled_events.update(status=AlertEvent.Status.CANCELLED)
    elif action == PassengerResponse.Action.RESUME_ALERTS:
        booking.alerts_paused = False
    elif action == PassengerResponse.Action.CANCEL_REMINDERS:
        booking.boarding_alerts_stopped = True
        booking.destination_alerts_stopped = True
        cancelled_events.update(status=AlertEvent.Status.CANCELLED)

    if action == PassengerResponse.Action.CANCEL_REMINDERS:
        booking.reminders_cancelled_at = timezone.now()

    booking.save(update_fields=(
        "boarding_alerts_stopped",
        "destination_alerts_stopped",
        "alerts_paused",
        "reminders_cancelled_at",
    ))
    return response, ACTION_MESSAGES[action]
