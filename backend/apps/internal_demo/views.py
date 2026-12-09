from django.core.exceptions import ValidationError as DjangoValidationError
from django.conf import settings
from django.db import transaction
from django.db.models import F, Q, Value
from django.db.models.functions import Lower, Replace
from django.core.paginator import Paginator
from django.utils import timezone
from django.shortcuts import get_object_or_404
from rest_framework import generics, permissions
from rest_framework.pagination import PageNumberPagination
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import User
from apps.accounts.permissions import IsCustomer
from apps.fleet.models import Bus
from apps.journeys.models import Journey
from apps.protection.response_services import ACTION_MESSAGES
from .models import (
    DemoCallSimulation,
    DemoBooking,
    DemoPassengerResponse,
    DemoScenario,
    DemoSessionEvent,
    DemoSupportRequest,
)
from .permissions import IsInternalDemoUser
from .serializers import (
    DemoBusSerializer,
    DemoCallActionSerializer,
    DemoCallSimulationSerializer,
    DemoCustomerBookingSerializer,
    DemoJourneySerializer,
    DemoPassengerResponseSerializer,
    DemoScenarioControlSerializer,
    DemoScenarioSerializer,
)
from .services import (
    cancel_pending_communications,
    control_scenario,
    record_session_event,
    stop_geometry_indices,
)


DEMO_ELIGIBLE_JOURNEY_STATUSES = (Journey.Status.SCHEDULED, Journey.Status.RUNNING)


class DemoListPaginator(Paginator):
    @property
    def count(self):
        return len(self.object_list)


class DemoListPagination(PageNumberPagination):
    django_paginator_class = DemoListPaginator


def demo_eligible_journeys(bus):
    candidates = Journey.objects.filter(
        bus=bus,
        bus__active=True,
        bus__verified=True,
        bus__demo_eligible=True,
        bus__operator__is_active=True,
        bus__operator__role=User.Role.OPERATOR,
        rtc_service__isnull=True,
        demo_eligible=True,
        status__in=DEMO_ELIGIBLE_JOURNEY_STATUSES,
        route__verified=True,
        route__source__verified=True,
        route__destination__verified=True,
        route__source__latitude__isnull=False,
        route__source__longitude__isnull=False,
        route__destination__latitude__isnull=False,
        route__destination__longitude__isnull=False,
        route__route_geometry__isnull=False,
    ).filter(
        Q(status=Journey.Status.RUNNING)
        | Q(status=Journey.Status.SCHEDULED, departure_time__gt=timezone.now())
    ).filter(
        Q(created_by__isnull=True) | Q(created_by_id=F("bus__operator_id"))
    ).exclude(route__route_stops__stop__verified=False).distinct().select_related(
        "bus", "route", "route__source", "route__destination",
    ).prefetch_related("route__route_stops__stop")
    available = []
    for journey in candidates:
        try:
            stop_geometry_indices(journey)
        except DjangoValidationError:
            continue
        available.append(journey)
    return available


def demo_eligibility_summary():
    now = timezone.now()
    buses = Bus.objects.all()
    valid_operators = Q(operator__is_active=True, operator__role=User.Role.OPERATOR)
    eligible_bus_base = buses.filter(
        active=True,
        verified=True,
        demo_eligible=True,
    ).filter(valid_operators)
    linked_private_journeys = Journey.objects.filter(
        bus__in=eligible_bus_base,
        rtc_service__isnull=True,
    )
    eligible_journey_candidates = linked_private_journeys.filter(
        demo_eligible=True,
        status__in=DEMO_ELIGIBLE_JOURNEY_STATUSES,
    ).filter(
        Q(status=Journey.Status.RUNNING)
        | Q(status=Journey.Status.SCHEDULED, departure_time__gt=now)
    ).filter(
        Q(created_by__isnull=True) | Q(created_by_id=F("bus__operator_id"))
    ).distinct().select_related(
        "bus", "route", "route__source", "route__destination",
    ).prefetch_related("route__route_stops__stop")
    eligible_by_bus = {
        bus.pk: demo_eligible_journeys(bus)
        for bus in eligible_bus_base.select_related("operator")
    }
    eligible_journey_count = sum(len(items) for items in eligible_by_bus.values())

    customer_name = getattr(settings, "BUS_TRIP_DEMO_CUSTOMER_USERNAME", "bus_customer")
    customer_ready = User.objects.filter(
        username=customer_name,
        role=User.Role.CUSTOMER,
        is_active=True,
    ).exists()

    counts = {
        "registered_buses": buses.count(),
        "inactive_buses": buses.filter(active=False).count(),
        "unverified_buses": buses.filter(verified=False).count(),
        "buses_with_invalid_operator": buses.filter(
            active=True, verified=True, demo_eligible=True,
        ).exclude(valid_operators).count(),
        "active_verified_buses_not_demo_enabled": buses.filter(
            active=True, verified=True, demo_eligible=False,
        ).count(),
        "demo_enabled_private_journeys": linked_private_journeys.filter(demo_eligible=True).count(),
        "private_journeys_not_demo_enabled": linked_private_journeys.filter(demo_eligible=False).count(),
        "private_journeys_with_invalid_creator": linked_private_journeys.filter(
            ~Q(created_by__isnull=True) & ~Q(created_by_id=F("bus__operator_id"))
        ).count(),
        "past_scheduled_private_journeys": linked_private_journeys.filter(
            status=Journey.Status.SCHEDULED,
            departure_time__lte=now,
        ).count(),
        "private_journeys_not_active": linked_private_journeys.exclude(
            status__in=DEMO_ELIGIBLE_JOURNEY_STATUSES,
        ).count(),
        "candidate_journeys_with_invalid_route_data": max(
            0, eligible_journey_candidates.count() - eligible_journey_count,
        ),
        "eligible_buses": sum(bool(items) for items in eligible_by_bus.values()),
        "eligible_journeys": eligible_journey_count,
    }

    reasons = []
    if counts["registered_buses"] == 0:
        reasons.append("No private buses are registered.")
    if counts["inactive_buses"]:
        reasons.append(f"Inactive registered buses: {counts['inactive_buses']}.")
    if counts["unverified_buses"]:
        reasons.append(f"Unverified buses: {counts['unverified_buses']}.")
    if counts["active_verified_buses_not_demo_enabled"]:
        reasons.append(
            "Active verified buses not explicitly demo-enabled: "
            f"{counts['active_verified_buses_not_demo_enabled']}."
        )
    if counts["buses_with_invalid_operator"]:
        reasons.append(
            "Demo-enabled buses with invalid or inactive operator ownership: "
            f"{counts['buses_with_invalid_operator']}."
        )
    if counts["eligible_buses"] == 0 and eligible_bus_base.exists():
        if linked_private_journeys.count() == 0:
            reasons.append("No private journeys are linked to the demo-enabled bus(es).")
        if counts["private_journeys_not_demo_enabled"]:
            reasons.append(
                "Linked private journeys not explicitly demo-enabled: "
                f"{counts['private_journeys_not_demo_enabled']}."
            )
        if counts["private_journeys_with_invalid_creator"]:
            reasons.append(
                "Linked private journeys created by an account other than the bus operator: "
                f"{counts['private_journeys_with_invalid_creator']}."
            )
        if counts["past_scheduled_private_journeys"]:
            reasons.append(
                f"Scheduled private journeys already departed: "
                f"{counts['past_scheduled_private_journeys']}."
            )
        if counts["private_journeys_not_active"]:
            reasons.append(
                f"Private journeys cancelled or completed: {counts['private_journeys_not_active']}."
            )
        if counts["candidate_journeys_with_invalid_route_data"]:
            reasons.append(
                "Journeys with incomplete or invalid route geometry/ordered stops: "
                f"{counts['candidate_journeys_with_invalid_route_data']}."
            )
        if not any((
            counts["private_journeys_not_demo_enabled"],
            counts["private_journeys_with_invalid_creator"],
            counts["past_scheduled_private_journeys"],
            counts["private_journeys_not_active"],
            counts["candidate_journeys_with_invalid_route_data"],
        )):
            reasons.append(
                "No linked journey meets the private, active, verified-route, and "
                "future-or-running requirements."
            )

    customer = User.objects.filter(
        username=customer_name,
        role=User.Role.CUSTOMER,
        is_active=True,
    ).first()
    authorized_demo_user = User.objects.filter(
        username=getattr(settings, "BUS_TRIP_DEMO_OPERATOR_USERNAME", ""),
        role=User.Role.DEMO,
        is_active=True,
    ).exists() if getattr(settings, "BUS_TRIP_DEMO_OPERATOR_USERNAME", "") else True
    active_verified_bus = eligible_bus_base.exists()
    demo_enabled_bus = active_verified_bus
    eligible_private_journey = eligible_journey_count > 0
    checks = [
        {
            "name": "Authorized demo user",
            "passed": authorized_demo_user,
            "detail": "The current account has an authorized DEMO role.",
            "action": "Sign in with an account whose role is DEMO.",
        },
        {
            "name": "Configured designated demo customer",
            "passed": customer_ready,
            "detail": f"Configured customer '{customer_name}' exists, is active, and has the customer role.",
            "action": f"Set BUS_TRIP_DEMO_CUSTOMER_USERNAME to an existing active customer account (current: '{customer_name}').",
        },
        {
            "name": "Active and verified private bus",
            "passed": active_verified_bus,
            "detail": "An active, verified private bus is available.",
            "action": "Activate and verify a private bus, and assign it to an active operator account.",
        },
        {
            "name": "Bus explicitly enabled for demo use",
            "passed": demo_enabled_bus,
            "detail": "The available bus has demo_eligible enabled.",
            "action": "In Django Admin, explicitly enable demo_eligible on the bus.",
        },
        {
            "name": "Active and verified private journey",
            "passed": eligible_private_journey,
            "detail": "An active or future private journey is eligible.",
            "action": "Configure a SCHEDULED future journey or RUNNING private journey with a verified bus.",
        },
        {
            "name": "Journey explicitly enabled for demo use",
            "passed": counts["demo_enabled_private_journeys"] > 0,
            "detail": "At least one linked private journey is explicitly demo-enabled.",
            "action": "An authorized administrator must set demo_eligible explicitly on the journey.",
        },
        {
            "name": "Journey departure date/time eligibility",
            "passed": counts["past_scheduled_private_journeys"] == 0 and eligible_private_journey,
            "detail": "At least one scheduled journey is in the future or is currently running.",
            "action": "Choose a valid future SCHEDULED journey or RUNNING journey.",
        },
        {
            "name": "Valid ordered journey stops",
            "passed": eligible_private_journey,
            "detail": "Eligible journeys have verified, ordered stops.",
            "action": "Correct route stop order and verify every stop in Django Admin.",
        },
        {
            "name": "Valid route geometry",
            "passed": counts["candidate_journeys_with_invalid_route_data"] == 0 and eligible_private_journey,
            "detail": "Eligible journeys have route geometry matched to ordered stops.",
            "action": "Provide valid route_geometry and coordinates that match the verified route stops.",
        },
        {
            "name": "Eligible boarding point",
            "passed": eligible_private_journey,
            "detail": "Verified boarding stops are available on eligible journeys.",
            "action": "Select a verified stop from the selected journey as the boarding point.",
        },
        {
            "name": "Eligible passenger destination",
            "passed": eligible_private_journey,
            "detail": "A later verified destination stop is available.",
            "action": "Select a verified route stop that follows the boarding point.",
        },
    ]

    return {
        "counts": counts,
        "reasons": reasons,
        "checks": checks,
        "demo_customer_ready": customer_ready,
        "demo_customer_warning": "" if customer_ready else (
            "The configured designated demo customer account is missing or inactive. "
            "Set BUS_TRIP_DEMO_CUSTOMER_USERNAME to an existing active customer account."
        ),
    }


class DemoEligibilityStatusView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsInternalDemoUser]

    def get(self, request):
        summary = demo_eligibility_summary()
        if summary["counts"]["eligible_buses"]:
            summary["message"] = (
                f"Eligible buses: {summary['counts']['eligible_buses']}. "
                f"Eligible journeys: {summary['counts']['eligible_journeys']}."
            )
        elif summary["reasons"]:
            summary["message"] = " ".join(summary["reasons"])
        else:
            summary["message"] = "No eligible buses are available."
        return Response(summary)


class DemoBusListView(generics.ListAPIView):
    permission_classes = [permissions.IsAuthenticated, IsInternalDemoUser]
    serializer_class = DemoBusSerializer
    pagination_class = DemoListPagination

    def get_queryset(self):
        buses = Bus.objects.filter(
            active=True,
            verified=True,
            demo_eligible=True,
            operator__is_active=True,
            operator__role=User.Role.OPERATOR,
            journeys__demo_eligible=True,
            journeys__rtc_service__isnull=True,
            journeys__status__in=DEMO_ELIGIBLE_JOURNEY_STATUSES,
            journeys__route__verified=True,
        ).distinct()
        search = self.request.query_params.get("search", "").strip()
        if search:
            normalized = search.casefold().replace(" ", "").replace("-", "").replace(".", "")
            buses = buses.annotate(
                normalized_registration=Replace(
                    Replace(
                        Replace(Lower("registration_number"), Value(" "), Value("")),
                        Value("-"), Value(""),
                    ),
                    Value("."), Value(""),
                ),
            ).filter(
                Q(registration_number__icontains=search)
                | Q(bus_name__icontains=search)
                | Q(fleet_name__icontains=search)
                | Q(normalized_registration__contains=normalized)
            )
        return [
            bus for bus in buses.select_related("operator").order_by("registration_number")
            if demo_eligible_journeys(bus)
        ]


class DemoJourneyListView(generics.ListAPIView):
    permission_classes = [permissions.IsAuthenticated, IsInternalDemoUser]
    serializer_class = DemoJourneySerializer
    pagination_class = DemoListPagination

    def get_queryset(self):
        bus = get_object_or_404(
            Bus.objects.filter(
                active=True,
                verified=True,
                demo_eligible=True,
                operator__is_active=True,
                operator__role=User.Role.OPERATOR,
            ),
            pk=self.kwargs["bus_id"],
        )
        return demo_eligible_journeys(bus)


class DemoScenarioListCreateView(generics.ListCreateAPIView):
    permission_classes = [permissions.IsAuthenticated, IsInternalDemoUser]
    serializer_class = DemoScenarioSerializer

    def get_queryset(self):
        return DemoScenario.objects.filter(owner=self.request.user).select_related(
            "bus", "journey__route", "journey__route__source", "journey__route__destination",
            "demo_booking__boarding_stop", "demo_booking__destination_stop",
        ).prefetch_related(
            "journey__route__route_stops__stop",
            "demo_booking__alert_events__call_simulation",
            "demo_booking__passenger_responses",
            "demo_booking__support_request",
            "events",
        )

    def perform_create(self, serializer):
        serializer.save(owner=self.request.user)


class DemoScenarioDetailView(generics.RetrieveUpdateDestroyAPIView):
    permission_classes = [permissions.IsAuthenticated, IsInternalDemoUser]
    serializer_class = DemoScenarioSerializer

    def get_queryset(self):
        return DemoScenario.objects.filter(owner=self.request.user).select_related(
            "bus", "journey__route", "journey__route__source", "journey__route__destination",
            "demo_booking__boarding_stop", "demo_booking__destination_stop",
        ).prefetch_related(
            "journey__route__route_stops__stop",
            "demo_booking__alert_events__call_simulation",
            "demo_booking__passenger_responses",
            "demo_booking__support_request",
            "events",
        )


class DemoScenarioControlView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsInternalDemoUser]

    def post(self, request, pk):
        scenario = get_object_or_404(
            DemoScenario.objects.filter(owner=request.user).select_related("journey__route"),
            pk=pk,
        )
        serializer = DemoScenarioControlSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            scenario = control_scenario(scenario, serializer.validated_data["action"])
        except DjangoValidationError as error:
            record_session_event(
                scenario,
                DemoSessionEvent.Type.CONTROL_ACTION_FAILED,
                "A demo control action was rejected.",
                status=DemoSessionEvent.Status.FAILED,
                metadata={
                    "action": serializer.validated_data["action"],
                    "error": error.messages,
                },
            )
            raise ValidationError(error.messages) from error
        scenario.refresh_from_db()
        return Response(DemoScenarioSerializer(scenario).data)


class CustomerDemoBookingListView(generics.ListAPIView):
    permission_classes = [permissions.IsAuthenticated, IsCustomer]
    serializer_class = DemoCustomerBookingSerializer

    def get_queryset(self):
        return DemoBooking.objects.filter(
            customer=self.request.user,
            scenario__journey__isnull=False,
        ).select_related(
            "scenario__bus", "scenario__journey__route",
            "scenario__journey__route__source", "scenario__journey__route__destination",
            "boarding_stop", "destination_stop",
        ).prefetch_related(
            "scenario__journey__route__route_stops__stop",
            "scenario__events",
            "alert_events__call_simulation",
            "passenger_responses",
            "support_request",
        ).order_by("-created_at")


class CustomerDemoPassengerResponseView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsCustomer]

    def get_booking(self, request, booking_id):
        return get_object_or_404(
            DemoBooking.objects.select_for_update().select_related("customer", "scenario"),
            pk=booking_id,
            customer=request.user,
        )

    @transaction.atomic
    def post(self, request, booking_id):
        booking = self.get_booking(request, booking_id)
        if (
            booking.status != DemoBooking.Status.CONFIRMED
            or booking.scenario.status in (
                DemoScenario.Status.COMPLETED,
                DemoScenario.Status.CANCELLED,
                DemoScenario.Status.FAILED,
            )
        ):
            raise ValidationError(
                "Passenger responses are unavailable for an ended, cancelled, or failed demo session."
            )
        serializer = DemoPassengerResponseSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        action = serializer.validated_data["action"]
        response = DemoPassengerResponse.objects.create(demo_booking=booking, action=action)
        record_session_event(
            booking.scenario,
            DemoSessionEvent.Type.PASSENGER_RESPONSE,
            f"Demo customer submitted {action.replace('_', ' ')}.",
            status=DemoSessionEvent.Status.SIMULATED,
            demo_booking=booking,
            metadata={"response_id": response.pk, "action": action},
            idempotency_key=f"response:{response.pk}",
        )
        if action == DemoPassengerResponse.Action.HUMAN_SUPPORT:
            support_request, created = DemoSupportRequest.objects.get_or_create(
                demo_booking=booking,
                defaults={
                    "customer": booking.customer,
                    "description": "Passenger requested demo human support.",
                },
            )
            if created:
                record_session_event(
                    booking.scenario,
                    DemoSessionEvent.Type.HUMAN_SUPPORT,
                    "Demo human support request recorded; no production ticket was created.",
                    status=DemoSessionEvent.Status.SIMULATED,
                    demo_booking=booking,
                    metadata={"support_request_id": support_request.pk},
                    idempotency_key=f"support:{support_request.pk}:created",
                )
        if action == DemoPassengerResponse.Action.ON_BUS:
            booking.boarding_alerts_stopped = True
        elif action == DemoPassengerResponse.Action.ARRIVED:
            booking.destination_alerts_stopped = True
        elif action == DemoPassengerResponse.Action.PAUSE_ALERTS:
            booking.alerts_paused = True
        elif action == DemoPassengerResponse.Action.RESUME_ALERTS:
            if booking.reminders_cancelled_at is not None:
                raise ValidationError("Cancelled demo reminders cannot be resumed.")
            booking.alerts_paused = False
        elif action == DemoPassengerResponse.Action.CANCEL_REMINDERS:
            booking.boarding_alerts_stopped = True
            booking.destination_alerts_stopped = True
            booking.reminders_cancelled_at = timezone.now()
        booking.save(update_fields=(
            "boarding_alerts_stopped", "destination_alerts_stopped",
            "alerts_paused", "reminders_cancelled_at",
        ))
        if action in (
            DemoPassengerResponse.Action.PAUSE_ALERTS,
            DemoPassengerResponse.Action.CANCEL_REMINDERS,
        ):
            cancel_pending_communications(booking.scenario, timezone.now())
        if action in (
            DemoPassengerResponse.Action.ON_BUS,
            DemoPassengerResponse.Action.COMING,
            DemoPassengerResponse.Action.MISSED_BUS,
            DemoPassengerResponse.Action.ARRIVED,
            DemoPassengerResponse.Action.HUMAN_SUPPORT,
        ):
            call = DemoCallSimulation.objects.select_for_update().filter(
                alert_event__demo_booking=booking,
                status__in=(
                    DemoCallSimulation.Status.RINGING,
                    DemoCallSimulation.Status.CONNECTED,
                    DemoCallSimulation.Status.MESSAGE_PLAYING,
                ),
            ).order_by("-started_at").first()
            if call:
                call.status = DemoCallSimulation.Status.RESPONSE_RECEIVED
                call.save(update_fields=("status", "updated_at"))
                record_session_event(
                    booking.scenario,
                    DemoSessionEvent.Type.CALL_RESPONSE_RECEIVED,
                    "Passenger response received during the simulated call.",
                    status=DemoSessionEvent.Status.SIMULATED,
                    demo_booking=booking,
                    metadata={"call_id": call.pk, "response_id": response.pk},
                    idempotency_key=f"call:{call.pk}:response:{response.pk}",
                )
        return Response({
            "response": DemoPassengerResponseSerializer(response).data,
            "message": (
                "Simulated demo support request recorded. No production support ticket was created."
                if action == DemoPassengerResponse.Action.HUMAN_SUPPORT
                else ACTION_MESSAGES[action]
            ),
        })


class CustomerDemoCallSimulationView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsCustomer]

    @transaction.atomic
    def post(self, request, booking_id, call_id):
        booking = get_object_or_404(
            DemoBooking.objects.select_for_update().select_related("scenario"),
            pk=booking_id,
            customer=request.user,
        )
        if booking.scenario.status in (
            DemoScenario.Status.COMPLETED,
            DemoScenario.Status.CANCELLED,
            DemoScenario.Status.FAILED,
        ):
            raise ValidationError(
                "Calls are unavailable for an ended, cancelled, or failed demo session."
            )
        call = get_object_or_404(
            DemoCallSimulation.objects.select_for_update().select_related(
                "alert_event__demo_booking",
            ),
            pk=call_id,
            alert_event__demo_booking=booking,
        )
        serializer = DemoCallActionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        action = serializer.validated_data["action"]
        transitions = {
            "answer": (
                DemoCallSimulation.Status.RINGING,
                DemoCallSimulation.Status.CONNECTED,
                DemoSessionEvent.Type.CALL_CONNECTED,
                "Demo customer answered the simulated call.",
            ),
            "play_message": (
                DemoCallSimulation.Status.CONNECTED,
                DemoCallSimulation.Status.MESSAGE_PLAYING,
                DemoSessionEvent.Type.CALL_MESSAGE_PLAYING,
                "Simulated voice message playback started.",
            ),
            "complete": (
                DemoCallSimulation.Status.MESSAGE_PLAYING,
                DemoCallSimulation.Status.COMPLETED,
                DemoSessionEvent.Type.CALL_COMPLETED,
                "Simulated voice message playback completed.",
            ),
            "miss": (
                DemoCallSimulation.Status.RINGING,
                DemoCallSimulation.Status.MISSED,
                DemoSessionEvent.Type.CALL_MISSED,
                "Demo customer missed the simulated call.",
            ),
            "fail": (
                (
                    DemoCallSimulation.Status.INITIATED,
                    DemoCallSimulation.Status.RINGING,
                    DemoCallSimulation.Status.CONNECTED,
                    DemoCallSimulation.Status.MESSAGE_PLAYING,
                ),
                DemoCallSimulation.Status.FAILED,
                DemoSessionEvent.Type.CALL_FAILED,
                "Simulated call failed.",
            ),
        }
        expected_status, next_status, event_type, description = transitions[action]
        expected_statuses = (
            expected_status if isinstance(expected_status, tuple) else (expected_status,)
        )
        if call.status not in expected_statuses:
            raise ValidationError(
                f"The call cannot {action.replace('_', ' ')} while it is {call.status}."
            )
        now = timezone.now()
        call.status = next_status
        fields = ["status", "updated_at"]
        if action == "answer":
            call.connected_at = now
            fields.append("connected_at")
        elif action in ("complete", "miss", "fail"):
            call.completed_at = now
            fields.append("completed_at")
            if call.connected_at:
                call.duration_seconds = max(0, int((now - call.connected_at).total_seconds()))
                fields.append("duration_seconds")
        call.save(update_fields=fields)
        record_session_event(
            booking.scenario,
            event_type,
            description,
            status=DemoSessionEvent.Status.SIMULATED,
            demo_booking=booking,
            metadata={"call_id": call.pk, "action": action},
            idempotency_key=f"call:{call.pk}:{next_status}",
        )
        return Response(DemoCallSimulationSerializer(call).data)
