from django.db.models import Q
from django.utils import timezone
from rest_framework import serializers

from .models import Bus


class BusSerializer(serializers.ModelSerializer):
    class Meta:
        model = Bus
        fields = ("id", "registration_number", "bus_name", "fleet_name", "capacity", "seat_numbers", "verified", "active")
        read_only_fields = ("id", "verified")

    def validate_seat_numbers(self, seats):
        if not isinstance(seats, list) or not seats or any(not isinstance(seat, str) or not seat.strip() for seat in seats):
            raise serializers.ValidationError("Provide a non-empty list of seat identifiers.")
        normalized = [seat.strip().casefold() for seat in seats]
        if len(normalized) != len(set(normalized)):
            raise serializers.ValidationError("Seat identifiers must be unique.")
        return [seat.strip() for seat in seats]

    def validate(self, attrs):
        seats = attrs.get("seat_numbers", getattr(self.instance, "seat_numbers", []))
        capacity = attrs.get("capacity", getattr(self.instance, "capacity", 0))
        if len(seats) > capacity:
            raise serializers.ValidationError({"seat_numbers": "Seat count cannot exceed bus capacity."})
        if self.instance:
            active_bookings = self.instance.journeys.filter(
                Q(bookings__status="confirmed")
                | Q(bookings__status="pending_payment", bookings__hold_expires_at__gt=timezone.now())
            )
            booked_seats = set(active_bookings.values_list("bookings__seat_number", flat=True))
            if not booked_seats.issubset(set(seats)):
                raise serializers.ValidationError({"seat_numbers": "Cannot remove seats reserved by active bookings."})
            if active_bookings.values("bookings__id").distinct().count() > capacity:
                raise serializers.ValidationError({"capacity": "Capacity cannot be lower than the number of active bookings."})
        if self.instance and self.instance.verified and "verified" in self.initial_data:
            raise serializers.ValidationError({"verified": "Operators cannot change verification status."})
        return attrs
