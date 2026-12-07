from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from rest_framework import serializers

from apps.fleet.models import Bus
from apps.geography.serializers import RouteSerializer, RouteStopSerializer
from apps.journeys.models import Journey
from .models import (
    DemoAlertEvent,
    DemoBooking,
    DemoGPSUpdate,
    DemoPassengerResponse,
    DemoScenario,
)
from .services import validate_demo_selection


class DemoBusSerializer(serializers.ModelSerializer):
    bus_number = serializers.CharField(source="registration_number", read_only=True)
    bus_type = serializers.SerializerMethodField()
    operator = serializers.SerializerMethodField()
    demo_eligibility_status = serializers.SerializerMethodField()

    class Meta:
        model = Bus
        fields = (
            "id", "bus_number", "registration_number", "bus_name", "bus_type",
            "fleet_name", "operator", "active", "verified", "demo_eligible",
            "demo_eligibility_status",
        )

    def get_bus_type(self, _bus):
        return None

    def get_operator(self, bus):
        display_name = bus.operator.get_full_name()
        return {
            "id": bus.operator_id,
            "username": bus.operator.username,
            "display_name": display_name or bus.operator.username,
        }

    def get_demo_eligibility_status(self, _bus):
        return "ELIGIBLE"


class DemoJourneySerializer(serializers.ModelSerializer):
    route_details = RouteSerializer(source="route", read_only=True)
    bus_number = serializers.CharField(source="bus.registration_number", read_only=True)
    source = serializers.CharField(source="route.source.name", read_only=True)
    destination = serializers.CharField(source="route.destination.name", read_only=True)
    stops = RouteStopSerializer(source="route.route_stops", many=True, read_only=True)
    journey_date = serializers.SerializerMethodField()
    active = serializers.SerializerMethodField()
    verified = serializers.SerializerMethodField()
    demo_eligibility_status = serializers.SerializerMethodField()
    seat_capacity = serializers.IntegerField(source="available_seat_capacity", read_only=True)
    seat_numbers = serializers.SerializerMethodField()

    class Meta:
        model = Journey
        fields = (
            "id", "bus_id", "bus_number", "source", "destination", "journey_date",
            "departure_time", "arrival_time", "status", "active", "verified",
            "demo_eligible", "demo_eligibility_status", "stops", "route_details",
            "seat_capacity", "seat_numbers",
        )

    def get_seat_numbers(self, journey):
        return journey.available_seat_numbers

    def get_journey_date(self, journey):
        return journey.departure_time.date()

    def get_active(self, journey):
        return journey.status in (Journey.Status.SCHEDULED, Journey.Status.RUNNING)

    def get_verified(self, journey):
        return journey.route.verified

    def get_demo_eligibility_status(self, _journey):
        return "ELIGIBLE"


class DemoScenarioSerializer(serializers.ModelSerializer):
    bus = serializers.PrimaryKeyRelatedField(queryset=Bus.objects.all(), write_only=True, required=False)
    journey = serializers.PrimaryKeyRelatedField(queryset=Journey.objects.all(), write_only=True, required=False)
    bus_id = serializers.IntegerField(read_only=True)
    journey_id = serializers.IntegerField(read_only=True)
    bus_number = serializers.CharField(source="bus.registration_number", read_only=True, allow_null=True)
    journey_details = DemoJourneySerializer(source="journey", read_only=True)
    route_details = serializers.SerializerMethodField()
    current_stop_name = serializers.SerializerMethodField()
    target_stop_name = serializers.SerializerMethodField()
    demo_booking_id = serializers.SerializerMethodField()
    passenger_id = serializers.SerializerMethodField()
    data_classification = serializers.SerializerMethodField()

    class Meta:
        model = DemoScenario
        fields = (
            "id", "name", "bus", "bus_id", "bus_number", "journey", "journey_id",
            "journey_details", "route_details", "source_label", "destination_label",
            "notes", "status", "current_stop_index", "target_stop_index",
            "current_stop_name", "target_stop_name", "current_latitude",
            "current_longitude", "last_gps_at", "started_at", "completed_at",
            "demo_booking_id", "passenger_id",
            "data_classification", "created_at", "updated_at",
        )
        read_only_fields = (
            "id", "bus_id", "journey_id", "source_label", "destination_label",
            "status", "current_stop_index", "target_stop_index", "current_latitude",
            "current_longitude", "last_gps_at", "started_at", "completed_at",
            "data_classification", "created_at", "updated_at",
        )

    def validate(self, attrs):
        if self.instance is None and ("bus" not in attrs or "journey" not in attrs):
            raise serializers.ValidationError("Select an eligible bus and one of its journeys.")
        if self.instance and ("bus" in attrs or "journey" in attrs):
            raise serializers.ValidationError("A scenario's selected bus and journey cannot be changed.")
        bus = attrs.get("bus")
        journey = attrs.get("journey")
        if journey is None and self.instance:
            journey = self.instance.journey
            bus = self.instance.bus
        if self.instance is None and journey is not None:
            try:
                validate_demo_selection(bus, journey)
            except DjangoValidationError as error:
                raise serializers.ValidationError(str(error)) from error
            customer_model = get_user_model()
            customer_name = getattr(settings, "BUS_TRIP_DEMO_CUSTOMER_USERNAME", "bus_customer")
            if not customer_model.objects.filter(
                username=customer_name, role="customer", is_active=True,
            ).exists():
                raise serializers.ValidationError(
                    "The designated demo customer account is unavailable or inactive."
                )
            attrs["source_label"] = journey.route.source.name
            attrs["destination_label"] = journey.route.destination.name
        return attrs

    def create(self, validated_data):
        bus = validated_data.pop("bus")
        journey = validated_data.pop("journey")
        customer_name = getattr(settings, "BUS_TRIP_DEMO_CUSTOMER_USERNAME", "bus_customer")
        with transaction.atomic():
            scenario = DemoScenario.objects.create(bus=bus, journey=journey, **validated_data)
            customer_model = get_user_model()
            try:
                customer = customer_model.objects.get(
                    username=customer_name, role="customer", is_active=True,
                )
            except customer_model.DoesNotExist as error:
                raise serializers.ValidationError(
                    "The designated demo customer account is unavailable or inactive."
                ) from error
            DemoBooking.objects.create(
                scenario=scenario,
                customer=customer,
                boarding_stop=journey.route.source,
                destination_stop=journey.route.destination,
            )
        return scenario

    def get_current_stop_name(self, scenario):
        if not scenario.journey_id:
            return None
        stops = list(scenario.journey.route.route_stops.select_related("stop").order_by("sequence"))
        if scenario.current_stop_index >= len(stops):
            return None
        return stops[scenario.current_stop_index].stop.name

    def get_target_stop_name(self, scenario):
        if not scenario.journey_id:
            return None
        stops = list(scenario.journey.route.route_stops.select_related("stop").order_by("sequence"))
        if scenario.target_stop_index >= len(stops):
            return None
        return stops[scenario.target_stop_index].stop.name

    def get_demo_booking_id(self, scenario):
        try:
            return scenario.demo_booking.id
        except DemoBooking.DoesNotExist:
            return None

    def get_passenger_id(self, scenario):
        try:
            return scenario.demo_booking.customer_id
        except DemoBooking.DoesNotExist:
            return None

    def get_data_classification(self, _scenario):
        return "SIMULATED — INTERNAL DEMO ONLY"

    def get_route_details(self, scenario):
        if not scenario.journey_id:
            return None
        return RouteSerializer(scenario.journey.route, context=self.context).data


class DemoScenarioControlSerializer(serializers.Serializer):
    action = serializers.ChoiceField(choices=(
        "start", "next_stop", "previous_stop", "pause", "resume", "advance", "end",
    ))


class DemoAlertEventSerializer(serializers.ModelSerializer):
    class Meta:
        model = DemoAlertEvent
        fields = ("id", "stage", "channel", "status", "content", "created_at", "processed_at")


class DemoGPSUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = DemoGPSUpdate
        fields = ("id", "latitude", "longitude", "recorded_at", "received_at")


class DemoPassengerResponseSerializer(serializers.ModelSerializer):
    class Meta:
        model = DemoPassengerResponse
        fields = ("id", "action", "created_at")
        read_only_fields = ("id", "created_at")


class DemoCustomerScenarioSerializer(serializers.ModelSerializer):
    journey_id = serializers.IntegerField(read_only=True)
    bus_number = serializers.CharField(source="bus.registration_number", read_only=True)
    route_details = RouteSerializer(source="journey.route", read_only=True)
    data_classification = serializers.SerializerMethodField()

    class Meta:
        model = DemoScenario
        fields = (
            "id", "journey_id", "bus_number", "source_label", "destination_label",
            "status", "current_stop_index", "target_stop_index", "current_latitude",
            "current_longitude", "last_gps_at", "started_at", "route_details",
            "data_classification",
        )

    def get_data_classification(self, _scenario):
        return "SIMULATED — INTERNAL DEMO ONLY"


class DemoCustomerBookingSerializer(serializers.ModelSerializer):
    scenario = DemoCustomerScenarioSerializer(read_only=True)
    alert_events = DemoAlertEventSerializer(many=True, read_only=True)
    latest_gps = serializers.SerializerMethodField()
    passenger_responses = DemoPassengerResponseSerializer(many=True, read_only=True)
    data_classification = serializers.SerializerMethodField()
    responses_allowed = serializers.SerializerMethodField()

    class Meta:
        model = DemoBooking
        fields = (
            "id", "scenario", "seat_number", "status", "boarding_alerts_stopped",
            "destination_alerts_stopped", "alerts_paused", "reminders_cancelled_at", "alert_events",
            "latest_gps", "passenger_responses", "data_classification",
            "responses_allowed",
        )

    def get_latest_gps(self, booking):
        update = booking.scenario.gps_updates.order_by("-recorded_at").first()
        return DemoGPSUpdateSerializer(update).data if update else None

    def get_data_classification(self, _booking):
        return "SIMULATED — INTERNAL DEMO ONLY"

    def get_responses_allowed(self, booking):
        return (
            booking.status == DemoBooking.Status.CONFIRMED
            and booking.scenario.status != DemoScenario.Status.COMPLETED
        )
