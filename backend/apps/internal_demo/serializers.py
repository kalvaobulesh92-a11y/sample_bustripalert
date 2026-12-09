from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from rest_framework import serializers

from apps.fleet.models import Bus
from apps.geography.models import Stop
from apps.geography.serializers import RouteSerializer, RouteStopSerializer
from apps.journeys.models import Journey
from .models import (
    DemoAlertEvent,
    DemoBooking,
    DemoCallSimulation,
    DemoGPSUpdate,
    DemoPassengerResponse,
    DemoScenario,
    DemoSessionEvent,
    DemoSupportRequest,
)
from .services import record_session_event, route_progress_percent, validate_demo_selection


def _route_progress_percent(scenario):
    if not scenario.journey_id:
        return None
    return route_progress_percent(scenario.journey, scenario.geometry_index)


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
    boarding_stop = serializers.PrimaryKeyRelatedField(
        queryset=Stop.objects.filter(verified=True), write_only=True, required=False,
    )
    destination_stop = serializers.PrimaryKeyRelatedField(
        queryset=Stop.objects.filter(verified=True), write_only=True, required=False,
    )
    bus_id = serializers.IntegerField(read_only=True)
    journey_id = serializers.IntegerField(read_only=True)
    bus_number = serializers.CharField(source="bus.registration_number", read_only=True, allow_null=True)
    journey_details = DemoJourneySerializer(source="journey", read_only=True)
    route_details = serializers.SerializerMethodField()
    current_stop_name = serializers.SerializerMethodField()
    target_stop_name = serializers.SerializerMethodField()
    route_progress_percent = serializers.SerializerMethodField()
    demo_booking_id = serializers.SerializerMethodField()
    passenger_id = serializers.SerializerMethodField()
    passenger_username = serializers.SerializerMethodField()
    boarding_stop_name = serializers.SerializerMethodField()
    boarding_stop_id = serializers.SerializerMethodField()
    destination_stop_name = serializers.SerializerMethodField()
    destination_stop_id = serializers.SerializerMethodField()
    alert_events = serializers.SerializerMethodField()
    passenger_responses = serializers.SerializerMethodField()
    support_request = serializers.SerializerMethodField()
    lifecycle_events = serializers.SerializerMethodField()
    data_classification = serializers.SerializerMethodField()

    class Meta:
        model = DemoScenario
        fields = (
            "id", "name", "bus", "bus_id", "bus_number", "journey", "journey_id",
            "boarding_stop", "destination_stop",
            "journey_details", "route_details", "source_label", "destination_label",
            "notes", "status", "current_stop_index", "target_stop_index",
            "current_stop_name", "target_stop_name", "route_progress_percent",
            "current_latitude",
            "current_longitude", "last_gps_at", "started_at", "completed_at",
            "demo_booking_id", "passenger_id", "passenger_username", "boarding_stop_name",
            "boarding_stop_id", "destination_stop_name", "destination_stop_id",
            "alert_events", "passenger_responses", "support_request", "lifecycle_events",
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
        if self.instance and any(
            field in attrs for field in ("bus", "journey", "boarding_stop", "destination_stop")
        ):
            raise serializers.ValidationError(
                "A scenario's selected bus, journey, and passenger stops cannot be changed."
            )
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
            route_stop_ids = list(
                journey.route.route_stops.order_by("sequence").values_list("stop_id", flat=True)
            )
            boarding_stop = attrs.get("boarding_stop", journey.route.source)
            destination_stop = attrs.get("destination_stop", journey.route.destination)
            try:
                boarding_index = route_stop_ids.index(boarding_stop.pk)
                destination_index = route_stop_ids.index(destination_stop.pk)
            except ValueError as error:
                raise serializers.ValidationError(
                    "Choose boarding and destination stops from the selected journey."
                ) from error
            if destination_index <= boarding_index:
                raise serializers.ValidationError(
                    "The passenger destination must follow the boarding point on the route."
                )
            attrs["boarding_stop"] = boarding_stop
            attrs["destination_stop"] = destination_stop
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
        boarding_stop = validated_data.pop("boarding_stop")
        destination_stop = validated_data.pop("destination_stop")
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
                boarding_stop=boarding_stop,
                destination_stop=destination_stop,
            )
            booking = scenario.demo_booking
            for event_type, key, description, metadata in (
                (
                    DemoSessionEvent.Type.SESSION_CREATED,
                    "created",
                    "Internal demo session created.",
                    {"scenario_id": scenario.pk},
                ),
                (
                    DemoSessionEvent.Type.BUS_SELECTED,
                    "bus-selected",
                    "Verified, demo-enabled bus selected.",
                    {"bus_id": bus.pk},
                ),
                (
                    DemoSessionEvent.Type.JOURNEY_SELECTED,
                    "journey-selected",
                    "Verified, demo-enabled journey selected.",
                    {"journey_id": journey.pk},
                ),
                (
                    DemoSessionEvent.Type.BOOKING_CREATED,
                    "booking-created",
                    "Isolated demo booking created for the designated customer.",
                    {
                        "demo_booking_id": booking.pk,
                        "boarding_stop_id": boarding_stop.pk,
                        "destination_stop_id": destination_stop.pk,
                    },
                ),
            ):
                record_session_event(
                    scenario,
                    event_type,
                    description,
                    status=DemoSessionEvent.Status.SIMULATED,
                    demo_booking=booking,
                    metadata=metadata,
                    idempotency_key=f"scenario:{scenario.pk}:{key}",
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

    def get_route_progress_percent(self, scenario):
        return _route_progress_percent(scenario)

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

    def get_passenger_username(self, scenario):
        try:
            return scenario.demo_booking.customer.username
        except DemoBooking.DoesNotExist:
            return None

    def get_boarding_stop_name(self, scenario):
        try:
            return scenario.demo_booking.boarding_stop.name
        except DemoBooking.DoesNotExist:
            return None

    def get_boarding_stop_id(self, scenario):
        try:
            return scenario.demo_booking.boarding_stop_id
        except DemoBooking.DoesNotExist:
            return None

    def get_destination_stop_name(self, scenario):
        try:
            return scenario.demo_booking.destination_stop.name
        except DemoBooking.DoesNotExist:
            return None

    def get_destination_stop_id(self, scenario):
        try:
            return scenario.demo_booking.destination_stop_id
        except DemoBooking.DoesNotExist:
            return None

    def get_alert_events(self, scenario):
        try:
            events = scenario.demo_booking.alert_events.all()
        except DemoBooking.DoesNotExist:
            return []
        return DemoAlertEventSerializer(events, many=True).data

    def get_passenger_responses(self, scenario):
        try:
            responses = scenario.demo_booking.passenger_responses.all()
        except DemoBooking.DoesNotExist:
            return []
        return DemoPassengerResponseSerializer(responses, many=True).data

    def get_support_request(self, scenario):
        try:
            request = scenario.demo_booking.support_request
        except (DemoBooking.DoesNotExist, DemoSupportRequest.DoesNotExist):
            return None
        return DemoSupportRequestSerializer(request).data

    def get_lifecycle_events(self, scenario):
        return DemoSessionEventSerializer(scenario.events.all(), many=True).data

    def get_data_classification(self, _scenario):
        return "SIMULATED — INTERNAL DEMO ONLY"

    def get_route_details(self, scenario):
        if not scenario.journey_id:
            return None
        return RouteSerializer(scenario.journey.route, context=self.context).data


class DemoScenarioControlSerializer(serializers.Serializer):
    action = serializers.ChoiceField(choices=(
        "start", "next_stop", "previous_stop", "pause", "resume", "advance", "end", "cancel",
    ))


class DemoAlertEventSerializer(serializers.ModelSerializer):
    call = serializers.SerializerMethodField()

    class Meta:
        model = DemoAlertEvent
        fields = ("id", "stage", "channel", "status", "content", "created_at", "processed_at", "call")

    def get_call(self, event):
        try:
            call = event.call_simulation
        except DemoCallSimulation.DoesNotExist:
            return None
        return DemoCallSimulationSerializer(call).data


class DemoCallSimulationSerializer(serializers.ModelSerializer):
    class Meta:
        model = DemoCallSimulation
        fields = (
            "id", "status", "voice_language", "started_at", "connected_at",
            "completed_at", "duration_seconds",
        )


class DemoSessionEventSerializer(serializers.ModelSerializer):
    class Meta:
        model = DemoSessionEvent
        fields = ("id", "event_type", "description", "status", "metadata", "created_at")


class DemoSupportRequestSerializer(serializers.ModelSerializer):
    class Meta:
        model = DemoSupportRequest
        fields = ("id", "status", "description", "created_at", "updated_at")


class DemoGPSUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = DemoGPSUpdate
        fields = ("id", "latitude", "longitude", "recorded_at", "received_at")


class DemoPassengerResponseSerializer(serializers.ModelSerializer):
    class Meta:
        model = DemoPassengerResponse
        fields = ("id", "action", "created_at")
        read_only_fields = ("id", "created_at")


class DemoCallActionSerializer(serializers.Serializer):
    action = serializers.ChoiceField(choices=(
        "answer", "play_message", "complete", "miss", "fail",
    ))


class DemoCustomerScenarioSerializer(serializers.ModelSerializer):
    journey_id = serializers.IntegerField(read_only=True)
    bus_number = serializers.CharField(source="bus.registration_number", read_only=True)
    route_progress_percent = serializers.SerializerMethodField()
    route_details = RouteSerializer(source="journey.route", read_only=True)
    data_classification = serializers.SerializerMethodField()
    lifecycle_events = serializers.SerializerMethodField()

    class Meta:
        model = DemoScenario
        fields = (
            "id", "journey_id", "bus_number", "source_label", "destination_label",
            "status", "current_stop_index", "target_stop_index", "current_latitude",
            "current_longitude", "last_gps_at", "started_at", "route_progress_percent",
            "route_details",
            "data_classification", "lifecycle_events",
        )

    def get_data_classification(self, _scenario):
        return "SIMULATED — INTERNAL DEMO ONLY"

    def get_route_progress_percent(self, scenario):
        return _route_progress_percent(scenario)

    def get_lifecycle_events(self, scenario):
        return DemoSessionEventSerializer(scenario.events.all(), many=True).data


class DemoCustomerBookingSerializer(serializers.ModelSerializer):
    scenario = DemoCustomerScenarioSerializer(read_only=True)
    alert_events = DemoAlertEventSerializer(many=True, read_only=True)
    boarding_stop_id = serializers.IntegerField(read_only=True)
    boarding_stop_name = serializers.CharField(source="boarding_stop.name", read_only=True)
    destination_stop_id = serializers.IntegerField(read_only=True)
    destination_stop_name = serializers.CharField(source="destination_stop.name", read_only=True)
    latest_gps = serializers.SerializerMethodField()
    passenger_responses = DemoPassengerResponseSerializer(many=True, read_only=True)
    data_classification = serializers.SerializerMethodField()
    responses_allowed = serializers.SerializerMethodField()
    support_request = serializers.SerializerMethodField()

    class Meta:
        model = DemoBooking
        fields = (
            "id", "scenario", "boarding_stop_id", "boarding_stop_name",
            "destination_stop_id", "destination_stop_name",
            "seat_number", "status", "boarding_alerts_stopped",
            "destination_alerts_stopped", "alerts_paused", "reminders_cancelled_at", "alert_events",
            "latest_gps", "passenger_responses", "support_request", "data_classification",
            "responses_allowed",
        )

    def get_latest_gps(self, booking):
        update = booking.scenario.gps_updates.order_by("-recorded_at").first()
        return DemoGPSUpdateSerializer(update).data if update else None

    def get_data_classification(self, _booking):
        return "SIMULATED — INTERNAL DEMO ONLY"

    def get_support_request(self, booking):
        try:
            request = booking.support_request
        except DemoSupportRequest.DoesNotExist:
            return None
        return DemoSupportRequestSerializer(request).data

    def get_responses_allowed(self, booking):
        return (
            booking.status == DemoBooking.Status.CONFIRMED
            and booking.scenario.status not in (
                DemoScenario.Status.COMPLETED,
                DemoScenario.Status.CANCELLED,
                DemoScenario.Status.FAILED,
            )
        )
