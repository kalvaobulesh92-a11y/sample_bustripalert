"""Geography API views for public search, operators, and custom pickup requests."""

import re
import uuid
from django.db import transaction
from django.db.models import Prefetch, Q
from django.shortcuts import get_object_or_404
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsOperator, log_audit
from apps.geography.models import (
    ApprovalStatus,
    BusStop,
    City,
    District,
    Locality,
    LocationApproval,
    LocationDataSource,
    Mandal,
    Route,
    RouteStop,
    State,
    Village,
)
from apps.geography.serializers import (
    BusStopSerializer,
    CitySerializer,
    CustomPickupRequestSerializer,
    DistrictSerializer,
    LocalitySerializer,
    LocationApprovalSerializer,
    LocationDataSourceSerializer,
    MandalSerializer,
    RouteSerializer,
    RouteStopSerializer,
    StateSerializer,
    VillageSerializer,
)


def _normalize_loc_token(val: str) -> str:
    return re.sub(r"[^a-z0-9]", "", (val or "").lower())


def _filter_stops_qs(qs, q: str, city_id=None, state_id=None, district_id=None):
    if city_id:
        qs = qs.filter(city_id=city_id)
    if state_id:
        qs = qs.filter(state_id=state_id)
    if district_id:
        qs = qs.filter(district_id=district_id)
    if q:
        norm_q = _normalize_loc_token(q)
        text_q = (
            Q(name__icontains=q)
            | Q(code__icontains=q)
            | Q(city__name__icontains=q)
            | Q(district__name__icontains=q)
            | Q(address__icontains=q)
            | Q(aliases__alias__icontains=q)
        )
        if norm_q:
            text_q |= Q(aliases__normalized_alias__icontains=norm_q)
        qs = qs.filter(text_q).distinct()
        # Also catch spacing-tolerant matches on stop names (e.g. "lbnagar" -> "LB Nagar")
        if norm_q and qs.count() == 0:
            all_ids = [
                s.id
                for s in BusStop.objects.filter(approval_status=ApprovalStatus.APPROVED, is_active=True)
                if norm_q in _normalize_loc_token(s.name) or norm_q in _normalize_loc_token(s.code)
            ]
            qs = BusStop.objects.filter(id__in=all_ids)
    return qs


class StateListView(generics.ListAPIView):
    permission_classes = [permissions.AllowAny]
    serializer_class = StateSerializer
    queryset = State.objects.filter(is_active=True)


class DistrictListView(generics.ListAPIView):
    permission_classes = [permissions.AllowAny]
    serializer_class = DistrictSerializer

    def get_queryset(self):
        qs = District.objects.filter(is_active=True).select_related("state")
        state_id = self.request.query_params.get("state")
        if state_id:
            qs = qs.filter(state_id=state_id)
        return qs


class CityListView(generics.ListAPIView):
    permission_classes = [permissions.AllowAny]
    serializer_class = CitySerializer

    def get_queryset(self):
        qs = City.objects.filter(is_active=True).select_related("district", "district__state")
        district_id = self.request.query_params.get("district")
        if district_id:
            qs = qs.filter(district_id=district_id)
        return qs


class MandalListView(generics.ListAPIView):
    permission_classes = [permissions.AllowAny]
    serializer_class = MandalSerializer

    def get_queryset(self):
        qs = Mandal.objects.filter(is_active=True).select_related("district")
        district_id = self.request.query_params.get("district")
        if district_id:
            qs = qs.filter(district_id=district_id)
        return qs


class LocalityListView(generics.ListAPIView):
    permission_classes = [permissions.AllowAny]
    serializer_class = LocalitySerializer

    def get_queryset(self):
        qs = Locality.objects.filter(is_active=True).select_related("city")
        city_id = self.request.query_params.get("city")
        if city_id:
            qs = qs.filter(city_id=city_id)
        return qs


class VillageListView(generics.ListAPIView):
    permission_classes = [permissions.AllowAny]
    serializer_class = VillageSerializer

    def get_queryset(self):
        qs = Village.objects.filter(is_active=True).select_related("mandal")
        mandal_id = self.request.query_params.get("mandal")
        if mandal_id:
            qs = qs.filter(mandal_id=mandal_id)
        return qs


class LocationDataSourceListView(generics.ListAPIView):
    permission_classes = [permissions.AllowAny]
    serializer_class = LocationDataSourceSerializer
    queryset = LocationDataSource.objects.all()
    pagination_class = None


class RouteStopsByRouteView(generics.ListAPIView):
    permission_classes = [permissions.AllowAny]
    serializer_class = RouteStopSerializer
    pagination_class = None

    def get_queryset(self):
        return RouteStop.objects.filter(
            route_id=self.kwargs["pk"],
            route__approval_status=ApprovalStatus.APPROVED,
            route__is_active=True,
            bus_stop__approval_status=ApprovalStatus.APPROVED,
            bus_stop__is_active=True,
        ).select_related("bus_stop__city", "bus_stop__state", "bus_stop__data_source")


class ApprovedPickupPointsView(generics.ListAPIView):
    permission_classes = [permissions.AllowAny]
    serializer_class = BusStopSerializer

    def get_queryset(self):
        qs = (
            BusStop.objects.filter(approval_status=ApprovalStatus.APPROVED, is_active=True)
            .select_related("state", "district", "city", "data_source")
            .prefetch_related("aliases")
        )
        return _filter_stops_qs(
            qs,
            q=self.request.query_params.get("q", "").strip(),
            city_id=self.request.query_params.get("city"),
            state_id=self.request.query_params.get("state"),
            district_id=self.request.query_params.get("district"),
        )


class SearchableLocationsView(generics.ListAPIView):
    """Paginated, partial, case-insensitive, spacing-tolerant location search."""

    permission_classes = [permissions.AllowAny]
    serializer_class = BusStopSerializer

    def get_queryset(self):
        qs = (
            BusStop.objects.filter(approval_status=ApprovalStatus.APPROVED, is_active=True)
            .select_related("state", "district", "city", "data_source")
            .prefetch_related("aliases")
        )
        return _filter_stops_qs(
            qs,
            q=self.request.query_params.get("q", "").strip(),
            city_id=self.request.query_params.get("city"),
            state_id=self.request.query_params.get("state"),
            district_id=self.request.query_params.get("district"),
        )


class VerifiedLocationsOverviewView(APIView):
    """Returns verified states, districts, cities, and approved active bus stops."""

    permission_classes = [permissions.AllowAny]

    def get(self, request):
        states = State.objects.filter(is_active=True)
        districts = District.objects.filter(is_active=True).select_related("state")
        cities = City.objects.filter(is_active=True).select_related("district", "district__state")
        stops = (
            BusStop.objects.filter(
                approval_status=ApprovalStatus.APPROVED,
                is_active=True,
            )
            .select_related("state", "district", "city", "data_source")
            .prefetch_related("aliases")
        )

        return Response(
            {
                "states": StateSerializer(states, many=True).data,
                "districts": DistrictSerializer(districts, many=True).data,
                "cities": CitySerializer(cities, many=True).data,
                "stops": BusStopSerializer(stops, many=True).data,
            }
        )


class ApprovedBusStopListView(generics.ListAPIView):
    """Searchable list of approved active bus stops."""

    permission_classes = [permissions.AllowAny]
    serializer_class = BusStopSerializer
    pagination_class = None

    def get_queryset(self):
        qs = (
            BusStop.objects.filter(
                approval_status=ApprovalStatus.APPROVED,
                is_active=True,
            )
            .select_related("state", "district", "city", "data_source")
            .prefetch_related("aliases")
        )
        return _filter_stops_qs(
            qs,
            q=self.request.query_params.get("q", "").strip(),
            city_id=self.request.query_params.get("city"),
            state_id=self.request.query_params.get("state"),
            district_id=self.request.query_params.get("district"),
        )


class ApprovedRouteListView(generics.ListAPIView):
    """Approved routes with ordered stops and route geometry."""

    permission_classes = [permissions.AllowAny]
    serializer_class = RouteSerializer
    pagination_class = None

    def get_queryset(self):
        queryset = (
            Route.objects.filter(
                approval_status=ApprovalStatus.APPROVED,
                is_active=True,
                origin_stop__approval_status=ApprovalStatus.APPROVED,
                origin_stop__is_active=True,
                destination_stop__approval_status=ApprovalStatus.APPROVED,
                destination_stop__is_active=True,
            )
            .select_related(
                "origin_stop__city",
                "origin_stop__state",
                "destination_stop__city",
                "destination_stop__state",
                "route_data_source",
            )
            .prefetch_related(
                Prefetch(
                    "stops",
                    queryset=RouteStop.objects.select_related(
                        "bus_stop__city",
                        "bus_stop__state",
                        "bus_stop__data_source",
                    ).order_by("stop_order"),
                )
            )
        )
        query = self.request.query_params.get("q", "").strip()
        if query:
            queryset = queryset.filter(
                Q(code__icontains=query)
                | Q(name__icontains=query)
                | Q(origin_stop__name__icontains=query)
                | Q(origin_stop__city__name__icontains=query)
                | Q(origin_stop__state__name__icontains=query)
                | Q(destination_stop__name__icontains=query)
                | Q(destination_stop__city__name__icontains=query)
                | Q(destination_stop__state__name__icontains=query)
            ).distinct()
        return [route for route in queryset if route.get_eligibility()[0]]


class ApprovedRouteDetailView(generics.RetrieveAPIView):
    permission_classes = [permissions.AllowAny]
    serializer_class = RouteSerializer

    def get_queryset(self):
        return (
            Route.objects.filter(
                approval_status=ApprovalStatus.APPROVED,
                is_active=True,
                origin_stop__approval_status=ApprovalStatus.APPROVED,
                origin_stop__is_active=True,
                destination_stop__approval_status=ApprovalStatus.APPROVED,
                destination_stop__is_active=True,
            )
            .select_related(
                "origin_stop__city",
                "origin_stop__state",
                "destination_stop__city",
                "destination_stop__state",
                "route_data_source",
            )
            .prefetch_related(
                Prefetch(
                    "stops",
                    queryset=RouteStop.objects.select_related(
                        "bus_stop__city",
                        "bus_stop__state",
                        "bus_stop__data_source",
                    ).order_by("stop_order"),
                )
            )
        )


class OperatorCustomPickupCreateView(APIView):
    """Operator requests a new custom pickup point for admin review."""

    permission_classes = [IsOperator]

    @transaction.atomic
    def post(self, request):
        serializer = CustomPickupRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        code = (data.get("code") or f"CUST-{uuid.uuid4().hex[:8].upper()}").strip().upper()
        if BusStop.objects.filter(code=code).exists():
            return Response({"code": "A stop with this code already exists."}, status=status.HTTP_400_BAD_REQUEST)

        bus_stop = BusStop.objects.create(
            name=data["name"].strip(),
            code=code,
            stop_type=BusStop.StopType.CUSTOM_PICKUP,
            state=data["state"],
            district=data["district"],
            city=data.get("city"),
            address=data.get("address", ""),
            landmark_notes=data.get("landmark_notes", ""),
            latitude=data["latitude"],
            longitude=data["longitude"],
            source_type=BusStop.SourceType.OPERATOR_SUBMITTED,
            approval_status=ApprovalStatus.PENDING,
            submitted_by=request.user,
            is_active=False,
        )
        approval = LocationApproval.objects.create(
            bus_stop=bus_stop,
            requested_by=request.user,
            proposed_name=bus_stop.name,
            proposed_latitude=bus_stop.latitude,
            proposed_longitude=bus_stop.longitude,
            proposed_address=bus_stop.address,
            change_reason=data.get("change_reason", "New custom operator pickup point"),
            status=ApprovalStatus.PENDING,
        )
        log_audit(request.user, "CUSTOM_PICKUP_REQUESTED", "BusStop", bus_stop.id, {"code": code}, request)
        return Response(
            {
                "message": "Custom pickup point submitted for admin review.",
                "bus_stop": BusStopSerializer(bus_stop).data,
                "approval": LocationApprovalSerializer(approval).data,
            },
            status=status.HTTP_201_CREATED,
        )


class OperatorPickupCoordinateUpdateView(APIView):
    """Operator requests coordinate change for an operator-submitted pickup point.
    Requires admin re-approval before becoming active again.
    """

    permission_classes = [IsOperator]

    @transaction.atomic
    def patch(self, request, stop_id):
        bus_stop = get_object_or_404(BusStop, id=stop_id, submitted_by=request.user)
        lat = request.data.get("latitude")
        lng = request.data.get("longitude")
        if lat is None or lng is None:
            return Response({"detail": "Both latitude and longitude are required."}, status=status.HTTP_400_BAD_REQUEST)

        bus_stop.approval_status = ApprovalStatus.PENDING
        bus_stop.is_active = False
        bus_stop.save(update_fields=["approval_status", "is_active", "updated_at"])

        approval = LocationApproval.objects.create(
            bus_stop=bus_stop,
            requested_by=request.user,
            proposed_name=request.data.get("name", bus_stop.name),
            proposed_latitude=lat,
            proposed_longitude=lng,
            proposed_address=request.data.get("address", bus_stop.address),
            change_reason=request.data.get("change_reason", "Coordinate update requiring re-approval"),
            status=ApprovalStatus.PENDING,
        )
        log_audit(request.user, "PICKUP_COORDINATE_CHANGE_REQUESTED", "BusStop", bus_stop.id, {"approval_id": approval.id}, request)
        return Response(
            {
                "message": "Coordinate change submitted for admin re-approval. Stop is inactive until approved.",
                "approval": LocationApprovalSerializer(approval).data,
            }
        )


class OperatorMyLocationRequestsView(generics.ListAPIView):
    permission_classes = [IsOperator]
    serializer_class = LocationApprovalSerializer

    def get_queryset(self):
        return LocationApproval.objects.filter(requested_by=self.request.user).select_related("bus_stop", "requested_by")
