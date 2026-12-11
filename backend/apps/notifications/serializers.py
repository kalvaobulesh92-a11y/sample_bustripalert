"""Serializers for simulated calls, simulated SMS, and in-app notifications."""

from rest_framework import serializers
from apps.notifications.models import Notification, SimulatedCall, SimulatedSMS


class SimulatedCallSerializer(serializers.ModelSerializer):
    class Meta:
        model = SimulatedCall
        fields = [
            "id",
            "protection_session",
            "stage_code",
            "language",
            "script_text",
            "status",
            "passenger_action",
            "is_simulated",
            "is_demo",
            "created_at",
            "answered_at",
            "completed_at",
        ]


class SimulatedSMSSerializer(serializers.ModelSerializer):
    class Meta:
        model = SimulatedSMS
        fields = [
            "id",
            "protection_session",
            "stage_code",
            "language",
            "message_content",
            "trigger_reason",
            "delivery_status",
            "is_simulated",
            "is_demo",
            "created_at",
        ]


class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = [
            "id",
            "event_key",
            "category",
            "title",
            "body",
            "metadata",
            "is_read",
            "is_demo",
            "created_at",
        ]
