"""Serializers for seat maps, seat holds, bookings, and simulated payments."""

from rest_framework import serializers
from apps.bookings.models import (
    Booking,
    BookingSeat,
    BookingStatusHistory,
    PaymentSimulation,
)


class SeatHoldRequestSerializer(serializers.Serializer):
    journey_id = serializers.IntegerField()
    seat_ids = serializers.ListField(child=serializers.IntegerField(), min_length=1, max_length=6)
    boarding_stop_id = serializers.IntegerField()
    destination_stop_id = serializers.IntegerField()


class PassengerSeatInputSerializer(serializers.Serializer):
    seat_id = serializers.IntegerField()
    passenger_name = serializers.CharField(max_length=150)
    passenger_age = serializers.IntegerField(min_value=1, max_value=120, required=False, allow_null=True)
    passenger_gender = serializers.CharField(max_length=20, required=False, allow_blank=True)


class BookingCreateSerializer(serializers.Serializer):
    journey_id = serializers.IntegerField()
    boarding_stop_id = serializers.IntegerField()
    destination_stop_id = serializers.IntegerField()
    passengers = PassengerSeatInputSerializer(many=True, min_length=1, max_length=6)
    payment_method = serializers.ChoiceField(
        choices=PaymentSimulation.Method.choices,
        default=PaymentSimulation.Method.SIMULATED_UPI,
    )
    hold_token = serializers.UUIDField(required=False, allow_null=True)
    protection_enabled = serializers.BooleanField(default=True)
    simulate_failure = serializers.BooleanField(default=False)


class BookingSeatSerializer(serializers.ModelSerializer):
    seat_number = serializers.CharField(source="seat.seat_number", read_only=True)
    seat_type = serializers.CharField(source="seat.seat_type", read_only=True)

    class Meta:
        model = BookingSeat
        fields = ["id", "seat_id", "seat_number", "seat_type", "passenger_name", "passenger_age", "passenger_gender", "seat_fare", "is_active"]


class PaymentSimulationSerializer(serializers.ModelSerializer):
    booking_reference = serializers.CharField(source="booking.booking_reference", read_only=True)

    class Meta:
        model = PaymentSimulation
        fields = [
            "id",
            "booking_id",
            "booking_reference",
            "transaction_reference",
            "amount",
            "payment_method",
            "status",
            "is_simulated",
            "note",
            "created_at",
        ]


class BookingStatusHistorySerializer(serializers.ModelSerializer):
    class Meta:
        model = BookingStatusHistory
        fields = ["previous_status", "new_status", "reason", "created_at"]


class BookingSerializer(serializers.ModelSerializer):
    customer_name = serializers.CharField(source="customer.full_name", read_only=True)
    customer_email = serializers.CharField(source="customer.email", read_only=True)
    bus_name = serializers.CharField(source="journey.bus.bus_name", read_only=True)
    bus_number = serializers.CharField(source="journey.bus.bus_number", read_only=True)
    registration_number = serializers.CharField(source="journey.bus.registration_number", read_only=True)
    operator_name = serializers.CharField(source="journey.operator.company_name", read_only=True)
    journey_date = serializers.DateField(source="journey.journey_date", read_only=True)
    journey_status = serializers.CharField(source="journey.status", read_only=True)
    departure_datetime = serializers.DateTimeField(source="journey.departure_datetime", read_only=True)
    arrival_datetime = serializers.DateTimeField(source="journey.arrival_datetime", read_only=True)
    boarding_stop_name = serializers.CharField(source="boarding_stop.bus_stop.name", read_only=True)
    boarding_stop_order = serializers.IntegerField(source="boarding_stop.stop_order", read_only=True)
    boarding_scheduled_time = serializers.DateTimeField(source="boarding_stop.scheduled_departure", read_only=True)
    destination_stop_name = serializers.CharField(source="destination_stop.bus_stop.name", read_only=True)
    destination_stop_order = serializers.IntegerField(source="destination_stop.stop_order", read_only=True)
    destination_scheduled_time = serializers.DateTimeField(source="destination_stop.scheduled_arrival", read_only=True)
    booked_seats = BookingSeatSerializer(many=True, read_only=True)
    payments = PaymentSimulationSerializer(many=True, read_only=True)
    status_history = BookingStatusHistorySerializer(many=True, read_only=True)

    class Meta:
        model = Booking
        fields = [
            "id",
            "booking_reference",
            "customer_id",
            "customer_name",
            "customer_email",
            "journey_id",
            "bus_name",
            "bus_number",
            "registration_number",
            "operator_name",
            "journey_date",
            "journey_status",
            "departure_datetime",
            "arrival_datetime",
            "boarding_stop_id",
            "boarding_stop_name",
            "boarding_stop_order",
            "boarding_scheduled_time",
            "destination_stop_id",
            "destination_stop_name",
            "destination_stop_order",
            "destination_scheduled_time",
            "status",
            "total_amount",
            "passenger_count",
            "protection_enabled",
            "is_demo",
            "booked_seats",
            "payments",
            "status_history",
            "created_at",
            "updated_at",
        ]
