"""Serializers for customer support requests, messages, and status history."""

from rest_framework import serializers
from apps.support.models import SupportMessage, SupportRequest, SupportStatusHistory


class SupportMessageSerializer(serializers.ModelSerializer):
    sender_name = serializers.CharField(source="sender.full_name", read_only=True)
    sender_role = serializers.CharField(source="sender.role", read_only=True)

    class Meta:
        model = SupportMessage
        fields = ["id", "sender", "sender_name", "sender_role", "message", "is_staff_reply", "created_at"]
        read_only_fields = ["id", "sender", "is_staff_reply", "created_at"]


class SupportStatusHistorySerializer(serializers.ModelSerializer):
    class Meta:
        model = SupportStatusHistory
        fields = ["previous_status", "new_status", "note", "created_at"]


class SupportRequestSerializer(serializers.ModelSerializer):
    user_name = serializers.CharField(source="user.full_name", read_only=True)
    user_email = serializers.CharField(source="user.email", read_only=True)
    booking_reference = serializers.CharField(source="booking.booking_reference", read_only=True, default="")
    messages = SupportMessageSerializer(many=True, read_only=True)
    status_history = SupportStatusHistorySerializer(many=True, read_only=True)

    class Meta:
        model = SupportRequest
        fields = [
            "id",
            "ticket_number",
            "user_id",
            "user_name",
            "user_email",
            "booking",
            "booking_reference",
            "journey",
            "category",
            "subject",
            "status",
            "priority",
            "is_demo",
            "messages",
            "status_history",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "ticket_number", "user_id", "status", "is_demo", "created_at", "updated_at"]
