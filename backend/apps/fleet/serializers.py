"""Serializers for Operator fleet, seat layouts, and operator journey management."""

from django.db import transaction
from django.utils import timezone
from rest_framework import serializers

from apps.fleet.models import Bus, BusType, Operator, Seat, VerificationStatus
from apps.geography.models import ApprovalStatus, BusStop, Route, RouteStop
from apps.journeys.models import Journey, JourneyStop


class OperatorSerializer(serializers.ModelSerializer):
    owner_email = serializers.CharField(source="owner.email", read_only=True, default="")

    class Meta:
        model = Operator
        fields = [
            "id",
            "company_name",
            "operator_type",
            "license_number",
            "contact_phone",
            "contact_email",
            "verification_status",
            "rejection_reason",
            "is_active",
            "owner_email",
            "created_at",
        ]
        read_only_fields = ["id", "operator_type", "verification_status", "rejection_reason", "created_at"]


class BusTypeSerializer(serializers.ModelSerializer):
    class Meta:
        model = BusType
        fields = ["id", "name", "seat_layout_type", "has_ac", "has_sleeper", "description"]


class SeatSerializer(serializers.ModelSerializer):
    class Meta:
        model = Seat
        fields = ["id", "seat_number", "row_number", "column_position", "deck", "seat_type", "is_active"]


class BusSerializer(serializers.ModelSerializer):
    operator_name = serializers.CharField(source="operator.company_name", read_only=True)
    bus_type_name = serializers.CharField(source="bus_type.name", read_only=True, default="")
    seats = SeatSerializer(many=True, read_only=True)
    custom_seat_numbers = serializers.ListField(
        child=serializers.CharField(max_length=12),
        required=False,
        write_only=True,
    )

    class Meta:
        model = Bus
        fields = [
            "id",
            "operator",
            "operator_name",
            "bus_type",
            "bus_type_name",
            "bus_name",
            "bus_number",
            "registration_number",
            "seat_layout_type",
            "total_seats",
            "amenities",
            "verification_status",
            "is_active",
            "seats",
            "custom_seat_numbers",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "operator", "verification_status", "created_at", "updated_at"]

    def validate_total_seats(self, value):
        if value < 4 or value > 80:
            raise serializers.ValidationError("Total seats must be between 4 and 80.")
        return value

    def validate_seat_layout_type(self, value):
        if value not in ("2+2", "2+1"):
            raise serializers.ValidationError("Seat layout must be '2+2' or '2+1'.")
        return value

    def validate(self, attrs):
        total_seats = attrs.get("total_seats", getattr(self.instance, "total_seats", None))
        custom_seats = attrs.get("custom_seat_numbers")
        if custom_seats is not None:
            cleaned = [s.strip().upper() for s in custom_seats if s.strip()]
            if len(cleaned) != total_seats:
                raise serializers.ValidationError(
                    {"custom_seat_numbers": f"Must provide exactly {total_seats} seat numbers."}
                )
            if len(set(cleaned)) != len(cleaned):
                raise serializers.ValidationError(
                    {"custom_seat_numbers": "Duplicate seat numbers are not allowed."}
                )
            attrs["custom_seat_numbers"] = cleaned
        return attrs

    @transaction.atomic
    def create(self, validated_data):
        custom_seats = validated_data.pop("custom_seat_numbers", None)
        bus = Bus.objects.create(**validated_data)
        bus.generate_seats(custom_seat_numbers=custom_seats)
        return bus

    @transaction.atomic
    def update(self, instance, validated_data):
        custom_seats = validated_data.pop("custom_seat_numbers", None)
        layout_changed = (
            "seat_layout_type" in validated_data and validated_data["seat_layout_type"] != instance.seat_layout_type
        ) or ("total_seats" in validated_data and validated_data["total_seats"] != instance.total_seats)
        for attr, val in validated_data.items():
            setattr(instance, attr, val)
        instance.save()
        if custom_seats is not None or layout_changed:
            instance.generate_seats(custom_seat_numbers=custom_seats)
        return instance


class OperatorJourneyStopInputSerializer(serializers.Serializer):
    bus_stop_id = serializers.IntegerField()
    scheduled_arrival = serializers.DateTimeField(required=False, allow_null=True)
    scheduled_departure = serializers.DateTimeField(required=False, allow_null=True)
    fare_from_origin = serializers.DecimalField(max_digits=8, decimal_places=2, required=False, default=0)
    is_boarding_point = serializers.BooleanField(required=False, default=True)
    is_dropping_point = serializers.BooleanField(required=False, default=True)


class OperatorJourneyCreateSerializer(serializers.Serializer):
    bus_id = serializers.IntegerField()
    route_id = serializers.IntegerField()
    service_number = serializers.CharField(max_length=60, required=False, allow_blank=True)
    journey_name = serializers.CharField(max_length=160, required=False, allow_blank=True)
    journey_date = serializers.DateField()
    departure_datetime = serializers.DateTimeField()
    arrival_datetime = serializers.DateTimeField()
    base_fare = serializers.DecimalField(max_digits=8, decimal_places=2, min_value=0)
    stop_ids = serializers.ListField(
        child=serializers.IntegerField(),
        required=False,
        help_text="Optional subset of approved route stops (in route order). Defaults to all route stops.",
    )
    stops = OperatorJourneyStopInputSerializer(many=True, required=False)

    def validate(self, attrs):
        operator = self.context["operator"]
        try:
            bus = Bus.objects.get(id=attrs["bus_id"], operator=operator, is_active=True)
        except Bus.DoesNotExist:
            raise serializers.ValidationError({"bus_id": "Bus not found in your active fleet."})

        if operator.verification_status != VerificationStatus.VERIFIED:
            raise serializers.ValidationError("Your operator account must be verified before creating journeys.")
        if bus.verification_status != VerificationStatus.VERIFIED:
            raise serializers.ValidationError({"bus_id": "Selected bus must be verified by admin before scheduling journeys."})

        try:
            route = Route.objects.get(id=attrs["route_id"], approval_status=ApprovalStatus.APPROVED, is_active=True)
        except Route.DoesNotExist:
            raise serializers.ValidationError({"route_id": "Approved active route not found."})

        if attrs["arrival_datetime"] <= attrs["departure_datetime"]:
            raise serializers.ValidationError({"arrival_datetime": "Planned arrival must be after departure."})

        route_stops = list(
            RouteStop.objects.filter(route=route, bus_stop__approval_status=ApprovalStatus.APPROVED, bus_stop__is_active=True)
            .select_related("bus_stop")
            .order_by("stop_order")
        )
        if len(route_stops) < 15:
            raise serializers.ValidationError({"route_id": "Route must have at least 15 distinct verified stops."})
        eligible, reasons = route.get_eligibility()
        if not eligible:
            raise serializers.ValidationError({"route_id": "Route is incomplete: " + " ".join(reasons)})

        route_stop_by_bus_stop = {rs.bus_stop_id: rs for rs in route_stops}

        if attrs.get("stops"):
            requested_ids = [s["bus_stop_id"] for s in attrs["stops"]]
        elif attrs.get("stop_ids"):
            requested_ids = attrs["stop_ids"]
        else:
            requested_ids = [rs.bus_stop_id for rs in route_stops]

        if len(requested_ids) < 2:
            raise serializers.ValidationError("A journey requires at least a source stop and a destination stop.")
        if len(set(requested_ids)) != len(requested_ids):
            raise serializers.ValidationError("Duplicate stops are not allowed on a journey.")

        for sid in requested_ids:
            if sid not in route_stop_by_bus_stop:
                raise serializers.ValidationError(
                    f"Stop ID {sid} does not belong to approved route '{route.name}'."
                )

        # Validate stop ordering matches the approved route direction
        orders = [route_stop_by_bus_stop[sid].stop_order for sid in requested_ids]
        if orders != sorted(orders):
            raise serializers.ValidationError(
                "Selected stops must strictly follow the approved route stop order."
            )

        attrs["_bus"] = bus
        attrs["_route"] = route
        attrs["_route_stop_map"] = route_stop_by_bus_stop
        attrs["_ordered_stop_ids"] = requested_ids
        return attrs

    @transaction.atomic
    def create(self, validated_data):
        from apps.tracking.models import VehicleTrackingSession

        operator = self.context["operator"]
        user = self.context["request"].user
        bus = validated_data["_bus"]
        route = validated_data["_route"]
        route_stop_map = validated_data["_route_stop_map"]
        ordered_stop_ids = validated_data["_ordered_stop_ids"]
        custom_stops_meta = {s["bus_stop_id"]: s for s in validated_data.get("stops", [])}

        dep_dt = validated_data["departure_datetime"]
        arr_dt = validated_data["arrival_datetime"]
        total_seconds = max((arr_dt - dep_dt).total_seconds(), 60)

        journey = Journey.objects.create(
            operator=operator,
            bus=bus,
            route=route,
            service_number=validated_data.get("service_number", "").strip() or f"{bus.bus_number}-{validated_data['journey_date'].strftime('%m%d')}",
            journey_name=validated_data.get("journey_name", "").strip() or f"{bus.bus_name}: {route.origin_stop.name} → {route.destination_stop.name}",
            journey_date=validated_data["journey_date"],
            departure_datetime=dep_dt,
            arrival_datetime=arr_dt,
            base_fare=validated_data["base_fare"],
            status=Journey.Status.SCHEDULED,
            eligibility_status=Journey.EligibilityStatus.ELIGIBLE,
            is_bookable=True,
            source_provider=Journey.SourceProvider.PRIVATE_OPERATOR,
            is_demo_eligible=True,
            created_by=user,
        )

        first_rs = route_stop_map[ordered_stop_ids[0]]
        last_rs = route_stop_map[ordered_stop_ids[-1]]
        span_km = float(last_rs.distance_from_origin_km) - float(first_rs.distance_from_origin_km)
        span_km = span_km if span_km > 0 else float(len(ordered_stop_ids) - 1)

        base_fare = float(validated_data["base_fare"])

        for idx, sid in enumerate(ordered_stop_ids, start=1):
            rs = route_stop_map[sid]
            meta = custom_stops_meta.get(sid, {})
            rel_dist = float(rs.distance_from_origin_km) - float(first_rs.distance_from_origin_km)
            ratio = (rel_dist / span_km) if span_km > 0 else ((idx - 1) / max(len(ordered_stop_ids) - 1, 1))
            est_time = dep_dt + timezone.timedelta(seconds=int(total_seconds * ratio))
            fare_from_origin = meta.get("fare_from_origin", round(base_fare * ratio, 2))
            JourneyStop.objects.create(
                journey=journey,
                bus_stop=rs.bus_stop,
                stop_order=idx,
                scheduled_arrival=meta.get("scheduled_arrival") or est_time,
                scheduled_departure=meta.get("scheduled_departure") or est_time,
                distance_from_origin_km=round(max(rel_dist, 0), 2),
                fare_from_origin=fare_from_origin,
                is_boarding_point=meta.get("is_boarding_point", rs.is_boarding_allowed),
                is_dropping_point=meta.get("is_dropping_point", rs.is_dropping_allowed),
            )

        VehicleTrackingSession.objects.create(
            journey=journey,
            source_type=VehicleTrackingSession.SourceType.UNAVAILABLE,
            tracking_status=VehicleTrackingSession.TrackingStatus.UNAVAILABLE,
        )
        return journey
