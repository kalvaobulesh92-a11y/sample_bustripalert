"""Serializers for journey search, details, stop ordering, and provider attribution."""

from rest_framework import serializers
from apps.journeys.models import Journey, JourneyProviderReference, JourneyStop


class JourneyStopSerializer(serializers.ModelSerializer):
    bus_stop_id = serializers.IntegerField(source="bus_stop.id", read_only=True)
    stop_name = serializers.CharField(source="bus_stop.name", read_only=True)
    stop_code = serializers.CharField(source="bus_stop.code", read_only=True)
    city_name = serializers.CharField(source="bus_stop.city.name", read_only=True, default="")
    latitude = serializers.DecimalField(source="bus_stop.latitude", max_digits=9, decimal_places=6, read_only=True)
    longitude = serializers.DecimalField(source="bus_stop.longitude", max_digits=9, decimal_places=6, read_only=True)

    class Meta:
        model = JourneyStop
        fields = [
            "id",
            "bus_stop_id",
            "stop_name",
            "stop_code",
            "city_name",
            "latitude",
            "longitude",
            "stop_order",
            "scheduled_arrival",
            "scheduled_departure",
            "actual_arrival",
            "actual_departure",
            "distance_from_origin_km",
            "fare_from_origin",
            "is_boarding_point",
            "is_dropping_point",
        ]


class JourneyProviderReferenceSerializer(serializers.ModelSerializer):
    class Meta:
        model = JourneyProviderReference
        fields = ["provider_name", "external_service_id", "external_route_id", "source_url", "license_note", "last_synced_at"]


class JourneyDetailSerializer(serializers.ModelSerializer):
    bus_name = serializers.CharField(source="bus.bus_name", read_only=True)
    bus_number = serializers.CharField(source="bus.bus_number", read_only=True)
    registration_number = serializers.CharField(source="bus.registration_number", read_only=True)
    seat_layout_type = serializers.CharField(source="bus.seat_layout_type", read_only=True)
    total_seats = serializers.IntegerField(source="bus.total_seats", read_only=True)
    amenities = serializers.JSONField(source="bus.amenities", read_only=True)
    operator_name = serializers.CharField(source="operator.company_name", read_only=True)
    route_name = serializers.CharField(source="route.name", read_only=True)
    route_code = serializers.CharField(source="route.code", read_only=True)
    route_geometry = serializers.JSONField(source="route.geometry", read_only=True)
    stops = JourneyStopSerializer(many=True, read_only=True)
    provider_reference = JourneyProviderReferenceSerializer(read_only=True)
    duration_minutes = serializers.SerializerMethodField()
    tracking_status = serializers.SerializerMethodField()
    last_gps_at = serializers.SerializerMethodField()
    available_seats_count = serializers.SerializerMethodField()
    source_stop_name = serializers.SerializerMethodField()
    destination_stop_name = serializers.SerializerMethodField()
    segment_fare = serializers.SerializerMethodField()

    class Meta:
        model = Journey
        fields = [
            "id",
            "service_number",
            "journey_name",
            "journey_date",
            "departure_datetime",
            "arrival_datetime",
            "duration_minutes",
            "base_fare",
            "segment_fare",
            "status",
            "eligibility_status",
            "is_bookable",
            "source_provider",
            "rtc_reference_code",
            "is_demo_eligible",
            "bus_id",
            "bus_name",
            "bus_number",
            "registration_number",
            "seat_layout_type",
            "total_seats",
            "amenities",
            "operator_id",
            "operator_name",
            "route_id",
            "route_name",
            "route_code",
            "route_geometry",
            "source_stop_name",
            "destination_stop_name",
            "available_seats_count",
            "tracking_status",
            "last_gps_at",
            "provider_reference",
            "stops",
        ]

    def get_duration_minutes(self, obj):
        if obj.departure_datetime and obj.arrival_datetime:
            return int((obj.arrival_datetime - obj.departure_datetime).total_seconds() // 60)
        return None

    def get_tracking_status(self, obj):
        ts = getattr(obj, "tracking_session", None)
        return ts.tracking_status if ts else "UNAVAILABLE"

    def get_last_gps_at(self, obj):
        ts = getattr(obj, "tracking_session", None)
        return ts.last_gps_at if ts else None

    def get_source_stop_name(self, obj):
        stops = list(obj.stops.all())
        return stops[0].bus_stop.name if stops else obj.route.origin_stop.name

    def get_destination_stop_name(self, obj):
        stops = list(obj.stops.all())
        return stops[-1].bus_stop.name if stops else obj.route.destination_stop.name

    def get_segment_fare(self, obj):
        if not obj.is_bookable:
            return None
        board_id = self.context.get("source_stop_id")
        dest_id = self.context.get("destination_stop_id")
        if board_id and dest_id:
            stops_by_bs = {s.bus_stop_id: s for s in obj.stops.all()}
            b = stops_by_bs.get(int(board_id))
            d = stops_by_bs.get(int(dest_id))
            if b and d and b.stop_order < d.stop_order:
                diff = float(d.fare_from_origin) - float(b.fare_from_origin)
                return round(max(diff, float(obj.base_fare) * 0.25), 2)
        return float(obj.base_fare)

    def get_available_seats_count(self, obj):
        if not obj.is_bookable:
            return None
        from apps.bookings.services import get_unavailable_seat_ids

        board_id = self.context.get("source_stop_id")
        dest_id = self.context.get("destination_stop_id")
        stops_by_bs = {s.bus_stop_id: s for s in obj.stops.all()}
        ordered = sorted(stops_by_bs.values(), key=lambda s: s.stop_order)
        if not ordered:
            return 0
        b_stop = stops_by_bs.get(int(board_id)) if board_id else ordered[0]
        d_stop = stops_by_bs.get(int(dest_id)) if dest_id else ordered[-1]
        if not b_stop or not d_stop or b_stop.stop_order >= d_stop.stop_order:
            return 0
        unavailable = get_unavailable_seat_ids(obj, b_stop, d_stop)
        active_seats = obj.bus.seats.filter(is_active=True).count()
        return max(active_seats - len(unavailable), 0)
