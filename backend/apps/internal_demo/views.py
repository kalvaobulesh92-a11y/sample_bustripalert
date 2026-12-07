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
    DemoBooking,
    DemoPassengerResponse,
    DemoScenario,
)
from .permissions import IsInternalDemoUser
from .serializers import (
    DemoBusSerializer,
    DemoCustomerBookingSerializer,
    DemoJourneySerializer,
    DemoPassengerResponseSerializer,
    DemoScenarioControlSerializer,
    DemoScenarioSerializer,
)
from .services import control_scenario, stop_geometry_indices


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

    return {
        "counts": counts,
        "reasons": reasons,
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
        ).prefetch_related("journey__route__route_stops__stop")

    def perform_create(self, serializer):
        serializer.save(owner=self.request.user)


class DemoScenarioDetailView(generics.RetrieveUpdateDestroyAPIView):
    permission_classes = [permissions.IsAuthenticated, IsInternalDemoUser]
    serializer_class = DemoScenarioSerializer

    def get_queryset(self):
        return DemoScenario.objects.filter(owner=self.request.user).select_related(
            "bus", "journey__route", "journey__route__source", "journey__route__destination",
        ).prefetch_related("journey__route__route_stops__stop")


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
        ).prefetch_related(
            "scenario__journey__route__route_stops__stop",
            "alert_events", "passenger_responses",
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
            or booking.scenario.status == DemoScenario.Status.COMPLETED
        ):
            raise ValidationError("Passenger responses are unavailable for a completed demo session.")
        serializer = DemoPassengerResponseSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        action = serializer.validated_data["action"]
        response = DemoPassengerResponse.objects.create(demo_booking=booking, action=action)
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
        return Response({
            "response": DemoPassengerResponseSerializer(response).data,
            "message": ACTION_MESSAGES[action],
        })
