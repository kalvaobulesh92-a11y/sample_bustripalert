"""Geography, verified stops, routes, and custom pickup approval serializers."""

from rest_framework import serializers
from apps.geography.models import (
    ApprovalStatus,
    BusStop,
    City,
    District,
    Landmark,
    Locality,
    LocationAlias,
    LocationApproval,
    LocationDataSource,
    Mandal,
    Route,
    RouteStop,
    State,
    Village,
)


class LocationDataSourceSerializer(serializers.ModelSerializer):
    class Meta:
        model = LocationDataSource
        fields = ["id", "name", "source_url", "license_info", "verification_notes", "is_verified", "last_imported_at"]


class MandalSerializer(serializers.ModelSerializer):
    district_name = serializers.CharField(source="district.name", read_only=True)

    class Meta:
        model = Mandal
        fields = ["id", "name", "district", "district_name", "is_active"]


class LocalitySerializer(serializers.ModelSerializer):
    city_name = serializers.CharField(source="city.name", read_only=True)

    class Meta:
        model = Locality
        fields = ["id", "name", "city", "city_name", "mandal", "latitude", "longitude", "is_active"]


class VillageSerializer(serializers.ModelSerializer):
    mandal_name = serializers.CharField(source="mandal.name", read_only=True)

    class Meta:
        model = Village
        fields = ["id", "name", "mandal", "mandal_name", "latitude", "longitude", "is_active"]


class LandmarkSerializer(serializers.ModelSerializer):
    class Meta:
        model = Landmark
        fields = ["id", "name", "bus_stop", "city", "latitude", "longitude", "is_active"]


class StateSerializer(serializers.ModelSerializer):
    class Meta:
        model = State
        fields = ["id", "name", "code", "is_active"]


class DistrictSerializer(serializers.ModelSerializer):
    state_name = serializers.CharField(source="state.name", read_only=True)

    class Meta:
        model = District
        fields = ["id", "name", "state", "state_name", "is_active"]


class CitySerializer(serializers.ModelSerializer):
    district_name = serializers.CharField(source="district.name", read_only=True)
    state_name = serializers.CharField(source="district.state.name", read_only=True)

    class Meta:
        model = City
        fields = ["id", "name", "district", "district_name", "state_name", "latitude", "longitude", "is_active"]


class BusStopSerializer(serializers.ModelSerializer):
    city_name = serializers.CharField(source="city.name", read_only=True, default="")
    district_name = serializers.CharField(source="district.name", read_only=True)
    state_name = serializers.CharField(source="state.name", read_only=True)
    state_code = serializers.CharField(source="state.code", read_only=True)
    data_source_name = serializers.CharField(source="data_source.name", read_only=True, default="")
    aliases = serializers.SerializerMethodField()

    class Meta:
        model = BusStop
        fields = [
            "id",
            "name",
            "code",
            "stop_type",
            "state",
            "state_name",
            "state_code",
            "district",
            "district_name",
            "city",
            "city_name",
            "locality",
            "address",
            "landmark_notes",
            "latitude",
            "longitude",
            "source_type",
            "data_source_name",
            "aliases",
            "approval_status",
            "gps_verification_status",
            "is_active",
        ]

    def get_aliases(self, obj):
        return [a.alias for a in obj.aliases.all()]


class RouteStopSerializer(serializers.ModelSerializer):
    bus_stop_id = serializers.IntegerField(source="bus_stop.id", read_only=True)
    stop_name = serializers.CharField(source="bus_stop.name", read_only=True)
    stop_code = serializers.CharField(source="bus_stop.code", read_only=True)
    city_name = serializers.CharField(source="bus_stop.city.name", read_only=True, default="")
    state_name = serializers.CharField(source="bus_stop.state.name", read_only=True)
    state_code = serializers.CharField(source="bus_stop.state.code", read_only=True)
    data_source_name = serializers.CharField(source="bus_stop.data_source.name", read_only=True, default="")
    latitude = serializers.DecimalField(source="bus_stop.latitude", max_digits=9, decimal_places=6, read_only=True)
    longitude = serializers.DecimalField(source="bus_stop.longitude", max_digits=9, decimal_places=6, read_only=True)

    class Meta:
        model = RouteStop
        fields = [
            "id",
            "bus_stop_id",
            "stop_name",
            "stop_code",
            "city_name",
            "state_name",
            "state_code",
            "data_source_name",
            "latitude",
            "longitude",
            "stop_order",
            "distance_from_origin_km",
            "estimated_minutes_from_origin",
            "is_boarding_allowed",
            "is_dropping_allowed",
        ]


class RouteSerializer(serializers.ModelSerializer):
    origin_name = serializers.CharField(source="origin_stop.name", read_only=True)
    destination_name = serializers.CharField(source="destination_stop.name", read_only=True)
    origin_city_name = serializers.CharField(source="origin_stop.city.name", read_only=True, default="")
    destination_city_name = serializers.CharField(source="destination_stop.city.name", read_only=True, default="")
    origin_state_name = serializers.CharField(source="origin_stop.state.name", read_only=True)
    destination_state_name = serializers.CharField(source="destination_stop.state.name", read_only=True)
    route_data_source_name = serializers.CharField(source="route_data_source.name", read_only=True, default="")
    stops = RouteStopSerializer(many=True, read_only=True)
    eligible_for_new_journey = serializers.SerializerMethodField()
    eligibility_reasons = serializers.SerializerMethodField()

    class Meta:
        model = Route
        fields = [
            "id",
            "name",
            "code",
            "origin_stop",
            "origin_name",
            "origin_city_name",
            "origin_state_name",
            "destination_stop",
            "destination_name",
            "destination_city_name",
            "destination_state_name",
            "total_distance_km",
            "estimated_duration_minutes",
            "geometry",
            "geometry_status",
            "route_data_source",
            "route_data_source_name",
            "source_url",
            "verification_notes",
            "approval_status",
            "is_active",
            "created_at",
            "updated_at",
            "stops",
            "eligible_for_new_journey",
            "eligibility_reasons",
        ]

    def get_eligible_for_new_journey(self, obj):
        eligible, _ = obj.get_eligibility()
        return eligible

    def get_eligibility_reasons(self, obj):
        _, reasons = obj.get_eligibility()
        return reasons


class LocationApprovalSerializer(serializers.ModelSerializer):
    bus_stop_name = serializers.CharField(source="bus_stop.name", read_only=True)
    requested_by_email = serializers.CharField(source="requested_by.email", read_only=True)

    class Meta:
        model = LocationApproval
        fields = [
            "id",
            "bus_stop",
            "bus_stop_name",
            "requested_by",
            "requested_by_email",
            "proposed_name",
            "proposed_latitude",
            "proposed_longitude",
            "proposed_address",
            "change_reason",
            "status",
            "reviewed_by",
            "review_notes",
            "reviewed_at",
            "created_at",
        ]
        read_only_fields = ["id", "requested_by", "status", "reviewed_by", "reviewed_at", "created_at"]


class CustomPickupRequestSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=150)
    code = serializers.CharField(max_length=40, required=False, allow_blank=True)
    state = serializers.PrimaryKeyRelatedField(queryset=State.objects.filter(is_active=True))
    district = serializers.PrimaryKeyRelatedField(queryset=District.objects.filter(is_active=True))
    city = serializers.PrimaryKeyRelatedField(queryset=City.objects.filter(is_active=True), required=False, allow_null=True)
    address = serializers.CharField(max_length=255, required=False, allow_blank=True)
    landmark_notes = serializers.CharField(max_length=255, required=False, allow_blank=True)
    latitude = serializers.DecimalField(max_digits=9, decimal_places=6)
    longitude = serializers.DecimalField(max_digits=9, decimal_places=6)
    change_reason = serializers.CharField(required=False, allow_blank=True)

    def validate(self, attrs):
        if float(attrs["latitude"]) == 0.0 and float(attrs["longitude"]) == 0.0:
            raise serializers.ValidationError("Valid non-zero GPS coordinates are required.")
        if attrs["district"].state_id != attrs["state"].id:
            raise serializers.ValidationError("Selected district does not belong to the selected state.")
        if attrs.get("city") and attrs["city"].district_id != attrs["district"].id:
            raise serializers.ValidationError("Selected city does not belong to the selected district.")
        return attrs
