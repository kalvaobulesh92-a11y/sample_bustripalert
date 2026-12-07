from django.core.signing import Signer
from rest_framework import serializers

from apps.geography.models import Stop
from .models import Booking


class BookingSerializer(serializers.ModelSerializer):
    journey_id = serializers.IntegerField(source="journey.id", read_only=True)
    journey_route = serializers.CharField(source="journey.route.name", read_only=True)
    ticket_qr_payload = serializers.SerializerMethodField()

    class Meta:
        model = Booking
        fields = ("id", "journey_id", "journey_route", "seat_number", "boarding_stop", "destination_stop",
                  "status", "payment_status", "hold_expires_at", "boarding_alerts_stopped",
                  "destination_alerts_stopped", "alerts_paused", "reminders_cancelled_at", "ticket_code",
                  "ticket_qr_payload", "created_at")
        read_only_fields = ("id", "status", "payment_status", "hold_expires_at", "boarding_alerts_stopped",
                            "destination_alerts_stopped", "alerts_paused", "reminders_cancelled_at", "ticket_code",
                            "ticket_qr_payload", "created_at")

    def get_ticket_qr_payload(self, booking):
        if booking.status != Booking.Status.CONFIRMED or booking.payment_status != Booking.PaymentStatus.SIMULATED:
            return None
        return Signer(salt="bustripalert.ticket").sign(str(booking.ticket_code))


class OperatorBookingSerializer(serializers.ModelSerializer):
    customer_username = serializers.CharField(source="customer.username", read_only=True)
    journey_route = serializers.CharField(source="journey.route.name", read_only=True)
    boarding_stop_name = serializers.CharField(source="boarding_stop.name", read_only=True, allow_null=True)
    destination_stop_name = serializers.CharField(source="destination_stop.name", read_only=True, allow_null=True)

    class Meta:
        model = Booking
        fields = (
            "id", "customer_username", "journey_route", "seat_number", "boarding_stop_name",
            "destination_stop_name", "status", "payment_status", "ticket_code", "created_at",
        )


class TicketValidationSerializer(serializers.Serializer):
    ticket_payload = serializers.CharField(trim_whitespace=True, max_length=256)


class BookingCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Booking
        fields = ("journey", "seat_number", "boarding_stop", "destination_stop")

    def validate(self, attrs):
        request = self.context["request"]
        if request.user.role != "customer":
            raise serializers.ValidationError("Only customer accounts can book journeys.")
        journey = attrs["journey"]
        if not journey.bookable:
            raise serializers.ValidationError({"journey": "This journey is not currently bookable."})
        seat = attrs["seat_number"].strip()
        if seat not in journey.available_seat_numbers:
            raise serializers.ValidationError({"seat_number": "Select a seat in the BusTripAlert-configured inventory."})
        attrs["seat_number"] = seat

        boarding = attrs.get("boarding_stop")
        destination = attrs.get("destination_stop")
        if bool(boarding) != bool(destination):
            raise serializers.ValidationError("Choose both a boarding stop and destination, or leave both unset.")
        if boarding and destination:
            ordered_stops = list(journey.route.route_stops.order_by("sequence").values_list("stop_id", flat=True))
            if boarding.pk not in ordered_stops or destination.pk not in ordered_stops:
                raise serializers.ValidationError("Selected stops must be on the journey's verified route.")
            if ordered_stops.index(boarding.pk) >= ordered_stops.index(destination.pk):
                raise serializers.ValidationError("Destination must occur after the boarding stop.")
            if not Stop.objects.filter(pk__in=(boarding.pk, destination.pk), verified=True).count() == 2:
                raise serializers.ValidationError("Boarding and destination stops must be verified.")
        return attrs
