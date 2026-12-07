from rest_framework import serializers

from .models import Route, RouteStop, Stop


class StopSerializer(serializers.ModelSerializer):
    class Meta:
        model = Stop
        fields = (
            "id", "name", "locality", "source_description", "latitude", "longitude",
            "source", "source_type", "external_id", "verification_status", "last_updated_at",
            "last_verified_at", "verified",
        )


class RouteStopSerializer(serializers.ModelSerializer):
    stop = StopSerializer(read_only=True)

    class Meta:
        model = RouteStop
        fields = ("sequence", "stop")


class RouteSerializer(serializers.ModelSerializer):
    source_id = serializers.IntegerField(read_only=True)
    destination_id = serializers.IntegerField(read_only=True)
    source_name = serializers.CharField(source="source.name", read_only=True)
    destination_name = serializers.CharField(source="destination.name", read_only=True)
    ordered_stops = RouteStopSerializer(source="route_stops", many=True, read_only=True)

    class Meta:
        model = Route
        fields = (
            "id", "name", "route_code", "source_id", "destination_id", "source_name", "destination_name",
            "verified", "source_attribution", "source_type", "external_id", "source_url", "source_license",
            "verification_status", "route_geometry", "route_distance_km",
            "estimated_duration_minutes", "last_updated_at", "last_verified_at", "ordered_stops",
        )


class RouteListSerializer(RouteSerializer):
    class Meta(RouteSerializer.Meta):
        fields = tuple(field for field in RouteSerializer.Meta.fields if field != "route_geometry")
