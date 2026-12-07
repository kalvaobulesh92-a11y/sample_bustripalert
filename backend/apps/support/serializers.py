from rest_framework import serializers

from .models import SupportTicket


class SupportTicketSerializer(serializers.ModelSerializer):
    class Meta:
        model = SupportTicket
        fields = (
            "id", "booking", "category", "subject", "description", "status",
            "resolution", "created_at", "updated_at",
        )
        read_only_fields = ("id", "status", "resolution", "created_at", "updated_at")

    def validate_booking(self, booking):
        request = self.context["request"]
        if booking is not None and booking.customer_id != request.user.id:
            raise serializers.ValidationError("Select a booking that belongs to you.")
        return booking
