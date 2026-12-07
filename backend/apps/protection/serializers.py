from rest_framework import serializers

from .models import AlertEvent


class AlertEventSerializer(serializers.ModelSerializer):
    class Meta:
        model = AlertEvent
        fields = ("id", "stage", "channel", "status", "content", "created_at", "processed_at")
