from datetime import timedelta

from django.utils import timezone
from rest_framework import serializers

from .models import GPSUpdate


class GPSUpdateSerializer(serializers.ModelSerializer):
    event_id = serializers.UUIDField()

    class Meta:
        model = GPSUpdate
        fields = ("journey", "event_id", "latitude", "longitude", "recorded_at")

    def validate(self, attrs):
        now = timezone.now()
        recorded_at = attrs["recorded_at"]
        if recorded_at > now + timedelta(minutes=2):
            raise serializers.ValidationError({"recorded_at": "GPS timestamp cannot be in the future."})
        if recorded_at < now - timedelta(hours=24):
            raise serializers.ValidationError({"recorded_at": "GPS update is too old to accept."})
        journey = attrs["journey"]
        if journey.bus_id is None:
            raise serializers.ValidationError({
                "journey": "Manual GPS updates cannot be attached to RTC-linked journeys without an authorized feed.",
            })
        if journey.bus.operator_id != self.context["request"].user.id:
            raise serializers.ValidationError({"journey": "You can only update GPS for your own bus journeys."})
        if journey.status not in ("scheduled", "running"):
            raise serializers.ValidationError({"journey": "GPS updates are not accepted for this journey status."})
        return attrs
