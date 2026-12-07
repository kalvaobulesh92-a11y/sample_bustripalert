from datetime import datetime

from django.db.models import Q
from django.utils import timezone
from rest_framework import serializers

from apps.fleet.models import Bus
from apps.fleet.serializers import BusSerializer
from apps.geography.models import Route
from apps.geography.serializers import RouteListSerializer
from .models import Journey, RTCService


class JourneySerializer(serializers.ModelSerializer):
    source_name = serializers.CharField(source="route.source.name", read_only=True)
    destination_name = serializers.CharField(source="route.destination.name", read_only=True)
    bus_display = serializers.SerializerMethodField()
    registration_number = serializers.SerializerMethodField()
    operator_name = serializers.SerializerMethodField()
    provider_label = serializers.SerializerMethodField()
    journey_source = serializers.SerializerMethodField()
    rtc_provider = serializers.SerializerMethodField()
    rtc_source_type = serializers.SerializerMethodField()
    rtc_feed_source_name = serializers.SerializerMethodField()
    rtc_source_notice = serializers.SerializerMethodField()
    rtc_service_code = serializers.SerializerMethodField()
    rtc_service_name = serializers.SerializerMethodField()
    rtc_stop_times = serializers.SerializerMethodField()
    rtc_source_url = serializers.SerializerMethodField()
    rtc_attribution = serializers.SerializerMethodField()
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    stop_count = serializers.SerializerMethodField()
    gps_status = serializers.SerializerMethodField()
    last_gps_update = serializers.SerializerMethodField()
    seat_availability_label = serializers.SerializerMethodField()
    available_seats = serializers.SerializerMethodField()
    seat_capacity = serializers.SerializerMethodField()
    bookable = serializers.BooleanField(read_only=True)
    route_details = RouteListSerializer(source="route", read_only=True)

    class Meta:
        model = Journey
        fields = ("id", "status", "status_label", "source_name", "destination_name",
                  "departure_time", "arrival_time", "bus_display", "registration_number", "operator_name",
                  "provider_label", "journey_source", "rtc_provider", "rtc_source_type",
                  "rtc_feed_source_name", "rtc_source_notice", "rtc_service_code", "rtc_service_name",
                  "rtc_stop_times", "rtc_source_url", "rtc_attribution", "seat_capacity", "stop_count",
                  "gps_status", "last_gps_update", "seat_availability_label", "available_seats",
                  "bookable", "route_details")

    def get_bus_display(self, obj):
        return obj.transport_display

    def get_registration_number(self, obj):
        return obj.bus.registration_number if obj.bus_id else None

    def get_operator_name(self, obj):
        operator = obj.bus.operator if obj.bus_id else obj.created_by
        if operator is None:
            return None
        return operator.get_full_name().strip() or operator.username

    def get_provider_label(self, obj):
        if obj.rtc_service_id:
            return f"BusTripAlert journey linked to {obj.rtc_service.feed.provider} service"
        return "Private operator"

    def get_journey_source(self, obj):
        return "rtc" if obj.rtc_service_id else "private"

    def get_rtc_provider(self, obj):
        return obj.rtc_service.feed.provider if obj.rtc_service_id else None

    def get_rtc_source_type(self, obj):
        return obj.rtc_service.feed.source_type if obj.rtc_service_id else None

    def get_rtc_feed_source_name(self, obj):
        return obj.rtc_service.feed.source_name if obj.rtc_service_id else None

    def get_rtc_source_notice(self, obj):
        return obj.rtc_service.feed.source_notice if obj.rtc_service_id else None

    def get_rtc_service_code(self, obj):
        return obj.rtc_service.service_code if obj.rtc_service_id else None

    def get_rtc_service_name(self, obj):
        return obj.rtc_service.service_name if obj.rtc_service_id else None

    def get_rtc_stop_times(self, obj):
        return obj.rtc_service.stop_times if obj.rtc_service_id else []

    def get_rtc_source_url(self, obj):
        return obj.rtc_service.feed.source_url if obj.rtc_service_id else None

    def get_rtc_attribution(self, obj):
        return obj.rtc_service.feed.attribution if obj.rtc_service_id else None

    def get_gps_status(self, obj):
        if obj.rtc_service_id:
            return "LIVE_GPS_UNAVAILABLE"
        update = self._latest_gps_update(obj)
        if not update:
            return "GPS_UNAVAILABLE"
        age_seconds = (timezone.now() - update.recorded_at).total_seconds()
        return "OPERATOR_REPORTED_FRESH" if 0 <= age_seconds <= 300 else "OPERATOR_REPORTED_STALE"

    def get_last_gps_update(self, obj):
        update = self._latest_gps_update(obj)
        return update.recorded_at if update else None

    def get_stop_count(self, obj):
        return len(obj.route.route_stops.all())

    def _latest_gps_update(self, obj):
        updates = getattr(obj, "_ordered_gps_updates", None)
        if updates is not None:
            return updates[0] if updates else None
        return obj.gps_updates.order_by("-recorded_at").first()

    def _occupied_seats(self, obj):
        now = timezone.now()
        return {
            booking.seat_number
            for booking in obj.bookings.all()
            if booking.status == "confirmed"
            or (
                booking.status == "pending_payment"
                and booking.hold_expires_at is not None
                and booking.hold_expires_at > now
            )
        }

    def get_seat_availability_label(self, obj):
        seat_numbers = obj.available_seat_numbers
        if not seat_numbers:
            return "Seat inventory not configured"
        available = len(set(seat_numbers) - self._occupied_seats(obj))
        return f"{available} BusTripAlert-managed seats" if available else "No BusTripAlert-managed seats available"

    def get_available_seats(self, obj):
        seat_numbers = obj.available_seat_numbers
        occupied = self._occupied_seats(obj)
        return [seat for seat in seat_numbers if seat not in occupied]

    def get_seat_capacity(self, obj):
        return obj.available_seat_capacity


class JourneyCreateSerializer(serializers.ModelSerializer):
    bus = serializers.PrimaryKeyRelatedField(queryset=Bus.objects.all())
    route = serializers.PrimaryKeyRelatedField(queryset=Route.objects.filter(verified=True))
    seat_capacity = serializers.IntegerField(min_value=1, required=False)
    seat_numbers = serializers.ListField(
        child=serializers.CharField(trim_whitespace=True), allow_empty=False, required=False,
    )

    class Meta:
        model = Journey
        fields = ("id", "bus", "route", "departure_time", "arrival_time", "seat_capacity", "seat_numbers")
        read_only_fields = ("id",)

    def validate(self, attrs):
        user = self.context["request"].user
        if self.instance and self.instance.rtc_service_id:
            raise serializers.ValidationError("RTC-linked journeys cannot be edited as private-bus journeys.")
        bus = attrs.get("bus", self.instance.bus if self.instance else None)
        route = attrs.get("route", self.instance.route if self.instance else None)
        departure_time = attrs.get("departure_time", self.instance.departure_time if self.instance else None)
        arrival_time = attrs.get("arrival_time", self.instance.arrival_time if self.instance else None)
        if user.role != user.Role.OPERATOR:
            raise serializers.ValidationError("Only an operator can manage private journeys.")
        if bus is None or route is None or departure_time is None:
            raise serializers.ValidationError("Bus, verified route, and departure time are required.")
        if bus.operator_id != user.id:
            raise serializers.ValidationError({"bus": "Select one of your own buses."})
        if not bus.active or not bus.verified:
            raise serializers.ValidationError({"bus": "Journey requires an active, verified bus."})
        if departure_time <= timezone.now():
            raise serializers.ValidationError({"departure_time": "Departure must be in the future."})
        if arrival_time and arrival_time <= departure_time:
            raise serializers.ValidationError({"arrival_time": "Arrival must be after departure."})
        capacity = attrs.get("seat_capacity", self.instance.seat_capacity if self.instance and self.instance.seat_capacity else bus.capacity)
        seats = attrs.get("seat_numbers", self.instance.seat_numbers if self.instance and self.instance.seat_numbers else bus.seat_numbers)
        if capacity > bus.capacity or len(seats) > capacity:
            raise serializers.ValidationError({"seat_capacity": "Journey capacity cannot exceed the registered bus or its configured seat layout."})
        if len({seat.casefold() for seat in seats}) != len(seats):
            raise serializers.ValidationError({"seat_numbers": "Seat identifiers must be unique."})
        if "seat_capacity" in attrs or "seat_numbers" in attrs:
            if len(seats) != capacity:
                raise serializers.ValidationError({"seat_numbers": "Configure exactly one unique seat identifier per journey seat."})
        if route.source_id == route.destination_id:
            raise serializers.ValidationError({"route": "Source and destination must differ."})
        if not route.source.verified or not route.destination.verified or route.route_stops.exclude(stop__verified=True).exists():
            raise serializers.ValidationError({"route": "Every route endpoint and intermediate stop must be verified."})
        if self.instance and self.instance.bookings.exists() and (
            bus.pk != self.instance.bus_id or route.pk != self.instance.route_id
        ):
            raise serializers.ValidationError("Bus or route cannot change after passenger bookings exist.")
        if self.instance and self.instance.bookings.filter(
            Q(status="confirmed") | Q(status="pending_payment", hold_expires_at__gt=timezone.now())
        ).exclude(seat_number__in=seats).exists():
            raise serializers.ValidationError({"seat_numbers": "Cannot remove seats reserved by active bookings."})
        if self.instance and (
            self.instance.status != Journey.Status.SCHEDULED
            or self.instance.departure_time <= timezone.now()
        ):
            raise serializers.ValidationError("Only future scheduled journeys can be edited.")
        return attrs

    def create(self, validated_data):
        return Journey.objects.create(**validated_data)


class RTCJourneyCreateSerializer(serializers.Serializer):
    service = serializers.PrimaryKeyRelatedField(
        source="rtc_service",
        queryset=RTCService.objects.filter(
            is_verified=True,
            is_active=True,
            feed__is_active=True,
            feed__rights_confirmed=True,
        ),
    )
    journey_date = serializers.DateField()
    departure_time = serializers.TimeField()
    arrival_date = serializers.DateField(required=False)
    arrival_time = serializers.TimeField(required=False, allow_null=True)
    seat_capacity = serializers.IntegerField(min_value=1)
    seat_numbers = serializers.ListField(
        child=serializers.CharField(trim_whitespace=True), allow_empty=False,
    )

    def validate(self, attrs):
        user = self.context["request"].user
        if user.role != user.Role.OPERATOR:
            raise serializers.ValidationError("Only an operator can create an RTC-linked journey.")

        service = attrs["rtc_service"]
        service_date = attrs["journey_date"]
        route = service.route
        if (
            not route.verified
            or not route.source.verified
            or not route.destination.verified
            or route.route_stops.exclude(stop__verified=True).exists()
        ):
            raise serializers.ValidationError({"service": "The RTC service route and every stop must be verified."})
        if not service.operates_on(service_date):
            raise serializers.ValidationError({"journey_date": "The selected RTC service is not published for this date."})

        departure_at = timezone.make_aware(datetime.combine(service_date, attrs["departure_time"]))
        arrival_date = attrs.get("arrival_date") or service_date
        arrival_time = attrs.get("arrival_time")
        arrival_at = timezone.make_aware(datetime.combine(arrival_date, arrival_time)) if arrival_time else None
        if departure_at <= timezone.now():
            raise serializers.ValidationError({"departure_time": "Departure must be in the future."})
        if arrival_at and arrival_at <= departure_at:
            raise serializers.ValidationError({"arrival_time": "Arrival must be after departure."})

        capacity = attrs["seat_capacity"]
        seats = attrs["seat_numbers"]
        if len(seats) != capacity:
            raise serializers.ValidationError({"seat_numbers": "Configure exactly one unique seat identifier per seat."})
        if len({seat.casefold() for seat in seats}) != len(seats):
            raise serializers.ValidationError({"seat_numbers": "Seat identifiers must be unique."})
        if Journey.objects.filter(
            created_by=user,
            rtc_service=service,
            departure_time=departure_at,
        ).exists():
            raise serializers.ValidationError({"service": "You already created this RTC journey at that departure time."})

        attrs["departure_at"] = departure_at
        attrs["arrival_at"] = arrival_at
        return attrs

    def create(self, validated_data):
        user = self.context["request"].user
        return Journey.objects.create(
            bus=None,
            rtc_service=validated_data["rtc_service"],
            created_by=user,
            route=validated_data["rtc_service"].route,
            departure_time=validated_data["departure_at"],
            arrival_time=validated_data["arrival_at"],
            seat_capacity=validated_data["seat_capacity"],
            seat_numbers=validated_data["seat_numbers"],
        )


class RTCServiceSerializer(serializers.ModelSerializer):
    provider = serializers.CharField(source="feed.provider", read_only=True)
    source_type = serializers.CharField(source="feed.source_type", read_only=True)
    feed_source_name = serializers.CharField(source="feed.source_name", read_only=True)
    source_notice = serializers.CharField(source="feed.source_notice", read_only=True)
    feed_version = serializers.CharField(source="feed.version", read_only=True)
    source_name = serializers.CharField(source="route.source.name", read_only=True)
    destination_name = serializers.CharField(source="route.destination.name", read_only=True)
    route_name = serializers.CharField(source="route.name", read_only=True)
    attribution = serializers.CharField(source="feed.attribution", read_only=True)
    source_url = serializers.URLField(source="feed.source_url", read_only=True)
    license_name = serializers.CharField(source="feed.license_name", read_only=True)
    license_url = serializers.URLField(source="feed.license_url", read_only=True)
    last_successful_update = serializers.DateTimeField(source="feed.last_successful_update", read_only=True)
    data_as_of = serializers.DateField(source="feed.data_as_of", read_only=True)
    freshness_note = serializers.CharField(source="feed.freshness_note", read_only=True)
    live_gps_status = serializers.SerializerMethodField()

    class Meta:
        model = RTCService
        fields = (
            "id", "provider", "source_type", "feed_source_name", "source_notice",
            "feed_version", "service_code", "service_name",
            "external_route_id", "external_trip_id", "external_service_id",
            "route_name", "source_name", "destination_name", "stop_times",
            "route_geometry", "service_calendar", "attribution", "source_url",
            "license_name", "license_url", "last_successful_update", "data_as_of",
            "freshness_note", "live_gps_status",
        )

    def get_live_gps_status(self, service):
        from .integrations import integration_for
        return integration_for(service.feed.provider).live_vehicle_status(service)["status"]
