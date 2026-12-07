from django.db import IntegrityError, transaction
from django.utils import timezone
from datetime import timedelta
from rest_framework.exceptions import APIException

from .models import Booking


class SeatConflict(APIException):
    status_code = 409
    default_detail = "That seat has already been reserved for this journey."
    default_code = "seat_unavailable"


def create_booking(*, customer, validated_data):
    journey = validated_data["journey"]
    try:
        with transaction.atomic():
            journey.__class__.objects.select_for_update().get(pk=journey.pk)
            Booking.objects.filter(
                journey=journey,
                status=Booking.Status.PENDING_PAYMENT,
                hold_expires_at__lte=timezone.now(),
            ).update(status=Booking.Status.CANCELLED)
            return Booking.objects.create(
                customer=customer,
                hold_expires_at=timezone.now() + timedelta(minutes=10),
                **validated_data,
            )
    except IntegrityError as error:
        raise SeatConflict() from error
