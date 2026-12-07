from rest_framework import serializers

from .models import PassengerResponse


class PassengerResponseSerializer(serializers.ModelSerializer):
    class Meta:
        model = PassengerResponse
        fields = ("id", "action", "created_at")
        read_only_fields = ("id", "created_at")


class PassengerResponseCreateSerializer(serializers.Serializer):
    action = serializers.ChoiceField(choices=PassengerResponse.Action.choices)
