"""Serializers for ProtectionSession, AlertDispatchLog, and PassengerResponse."""

from rest_framework import serializers
from apps.protection.models import AlertDispatchLog, PassengerResponse, ProtectionSession


class AlertDispatchLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = AlertDispatchLog
        fields = ["id", "alert_category", "stage_code", "call_dispatched", "sms_dispatched", "created_at"]


class PassengerResponseSerializer(serializers.ModelSerializer):
    class Meta:
        model = PassengerResponse
        fields = ["id", "action", "response_channel", "raw_text", "system_note", "created_at"]


class ProtectionSessionSerializer(serializers.ModelSerializer):
    booking_reference = serializers.CharField(source="booking.booking_reference", read_only=True)
    booking_status = serializers.CharField(source="booking.status", read_only=True)
    bus_name = serializers.CharField(source="journey.bus.bus_name", read_only=True)
    bus_number = serializers.CharField(source="journey.bus.bus_number", read_only=True)
    journey_status = serializers.CharField(source="journey.status", read_only=True)
    boarding_stop_name = serializers.CharField(source="boarding_stop.bus_stop.name", read_only=True)
    boarding_stop_order = serializers.IntegerField(source="boarding_stop.stop_order", read_only=True)
    destination_stop_name = serializers.CharField(source="destination_stop.bus_stop.name", read_only=True)
    destination_stop_order = serializers.IntegerField(source="destination_stop.stop_order", read_only=True)
    alert_logs = AlertDispatchLogSerializer(many=True, read_only=True)
    responses = PassengerResponseSerializer(many=True, read_only=True)

    class Meta:
        model = ProtectionSession
        fields = [
            "id",
            "booking_id",
            "booking_reference",
            "booking_status",
            "journey_id",
            "bus_name",
            "bus_number",
            "journey_status",
            "boarding_stop_name",
            "boarding_stop_order",
            "destination_stop_name",
            "destination_stop_order",
            "boarding_status",
            "destination_status",
            "is_paused",
            "boarding_reminders_cancelled",
            "destination_reminders_stopped",
            "grace_until_stop_order",
            "boarding_calls_sent",
            "boarding_sms_sent",
            "destination_calls_sent",
            "destination_sms_sent",
            "is_demo",
            "completed_at",
            "alert_logs",
            "responses",
            "created_at",
            "updated_at",
        ]
