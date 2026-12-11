"""Operator Dashboard views for managing own fleet, journeys, and bookings."""

from django.shortcuts import get_object_or_404
from rest_framework import generics, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsOperator, log_audit
from apps.bookings.models import Booking
from apps.fleet.models import Bus, BusType, Operator
from apps.fleet.serializers import (
    BusSerializer,
    BusTypeSerializer,
    OperatorJourneyCreateSerializer,
    OperatorSerializer,
)
from apps.fleet.services import ensure_operator_for_user
from apps.journeys.models import Journey


def get_operator_for_user(user) -> Operator:
    return ensure_operator_for_user(user)


class OperatorProfileView(generics.RetrieveUpdateAPIView):
    permission_classes = [IsOperator]
    serializer_class = OperatorSerializer

    def get_object(self):
        return get_operator_for_user(self.request.user)


class BusTypeListView(generics.ListAPIView):
    permission_classes = [IsOperator]
    serializer_class = BusTypeSerializer
    queryset = BusType.objects.all()
    pagination_class = None


class OperatorBusListCreateView(generics.ListCreateAPIView):
    permission_classes = [IsOperator]
    serializer_class = BusSerializer

    def get_queryset(self):
        operator = get_operator_for_user(self.request.user)
        return Bus.objects.filter(operator=operator).select_related("operator", "bus_type").prefetch_related("seats")

    def perform_create(self, serializer):
        operator = get_operator_for_user(self.request.user)
        bus = serializer.save(operator=operator)
        log_audit(self.request.user, "OPERATOR_BUS_CREATED", "Bus", bus.id, {"bus_number": bus.bus_number}, self.request)


class OperatorBusDetailView(generics.RetrieveUpdateDestroyAPIView):
    permission_classes = [IsOperator]
    serializer_class = BusSerializer

    def get_queryset(self):
        operator = get_operator_for_user(self.request.user)
        return Bus.objects.filter(operator=operator).select_related("operator", "bus_type").prefetch_related("seats")

    def perform_update(self, serializer):
        bus = serializer.save()
        log_audit(self.request.user, "OPERATOR_BUS_UPDATED", "Bus", bus.id, {"bus_number": bus.bus_number}, self.request)

    def perform_destroy(self, instance):
        # Soft deactivate if journeys exist, else delete
        if instance.journeys.exists():
            instance.is_active = False
            instance.save(update_fields=["is_active", "updated_at"])
        else:
            instance.delete()


class OperatorBusToggleActiveView(APIView):
    permission_classes = [IsOperator]

    def post(self, request, pk):
        operator = get_operator_for_user(request.user)
        bus = get_object_or_404(Bus, pk=pk, operator=operator)
        bus.is_active = not bus.is_active
        bus.save(update_fields=["is_active", "updated_at"])
        log_audit(request.user, "OPERATOR_BUS_TOGGLED", "Bus", bus.id, {"is_active": bus.is_active}, request)
        return Response({"id": bus.id, "is_active": bus.is_active})


class OperatorJourneyListCreateView(APIView):
    permission_classes = [IsOperator]

    def get(self, request):
        from apps.journeys.serializers import JourneyDetailSerializer

        operator = get_operator_for_user(request.user)
        qs = (
            Journey.objects.filter(operator=operator)
            .select_related("bus", "route", "operator", "tracking_session")
            .prefetch_related("stops__bus_stop__city")
            .order_by("-journey_date", "-departure_datetime")
        )
        return Response(JourneyDetailSerializer(qs, many=True).data)

    def post(self, request):
        from apps.journeys.serializers import JourneyDetailSerializer

        operator = get_operator_for_user(request.user)
        serializer = OperatorJourneyCreateSerializer(
            data=request.data,
            context={"operator": operator, "request": request},
        )
        serializer.is_valid(raise_exception=True)
        journey = serializer.save()
        log_audit(request.user, "OPERATOR_JOURNEY_CREATED", "Journey", journey.id, {"service_number": journey.service_number}, request)
        return Response(JourneyDetailSerializer(journey).data, status=status.HTTP_201_CREATED)


class OperatorJourneyDetailView(APIView):
    permission_classes = [IsOperator]

    def get(self, request, pk):
        from apps.journeys.serializers import JourneyDetailSerializer

        operator = get_operator_for_user(request.user)
        journey = get_object_or_404(
            Journey.objects.select_related("bus", "route", "operator", "tracking_session").prefetch_related("stops__bus_stop__city"),
            pk=pk,
            operator=operator,
        )
        return Response(JourneyDetailSerializer(journey).data)

    def patch(self, request, pk):
        from django.utils.dateparse import parse_date, parse_datetime
        from apps.journeys.serializers import JourneyDetailSerializer

        operator = get_operator_for_user(request.user)
        journey = get_object_or_404(Journey, pk=pk, operator=operator)
        allowed_fields = {"journey_name", "status", "base_fare"}
        updated = []
        for field in allowed_fields:
            if field in request.data:
                setattr(journey, field, request.data[field])
                updated.append(field)

        if "journey_date" in request.data:
            parsed_date = parse_date(str(request.data["journey_date"]))
            if not parsed_date:
                return Response({"journey_date": "Invalid date format (YYYY-MM-DD)."}, status=status.HTTP_400_BAD_REQUEST)
            journey.journey_date = parsed_date
            updated.append("journey_date")

        if "departure_datetime" in request.data:
            dep = parse_datetime(str(request.data["departure_datetime"]))
            if not dep:
                return Response({"departure_datetime": "Invalid ISO datetime."}, status=status.HTTP_400_BAD_REQUEST)
            journey.departure_datetime = dep
            updated.append("departure_datetime")

        if "arrival_datetime" in request.data:
            arr = parse_datetime(str(request.data["arrival_datetime"]))
            if not arr:
                return Response({"arrival_datetime": "Invalid ISO datetime."}, status=status.HTTP_400_BAD_REQUEST)
            journey.arrival_datetime = arr
            updated.append("arrival_datetime")

        if journey.arrival_datetime <= journey.departure_datetime:
            return Response(
                {"arrival_datetime": "Planned arrival must be after departure."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if updated:
            journey.save(update_fields=list(set(updated)) + ["updated_at"])
            log_audit(request.user, "OPERATOR_JOURNEY_UPDATED", "Journey", journey.id, {"fields": updated}, request)
        return Response(JourneyDetailSerializer(journey).data)


class OperatorBookingListView(APIView):
    permission_classes = [IsOperator]

    def get(self, request):
        from apps.bookings.serializers import BookingSerializer

        operator = get_operator_for_user(request.user)
        bookings = (
            Booking.objects.filter(journey__operator=operator, is_demo=False)
            .select_related("customer", "journey", "journey__bus", "boarding_stop__bus_stop", "destination_stop__bus_stop")
            .prefetch_related("booked_seats__seat", "payments")
        )
        return Response(BookingSerializer(bookings, many=True).data)
