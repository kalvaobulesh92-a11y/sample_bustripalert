"""Tracking API views for retrieving honest GPS status and ingesting authorized GPS pings."""

from django.shortcuts import get_object_or_404
from rest_framework import permissions, serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import UserRole
from apps.journeys.models import Journey
from apps.tracking.models import VehicleTrackingSession
from apps.tracking.services import build_tracking_payload, ingest_authorized_gps


class GPSIngestSerializer(serializers.Serializer):
    latitude = serializers.DecimalField(max_digits=9, decimal_places=6)
    longitude = serializers.DecimalField(max_digits=9, decimal_places=6)
    speed_kmh = serializers.DecimalField(max_digits=5, decimal_places=2, required=False, allow_null=True)
    accuracy_meters = serializers.DecimalField(max_digits=7, decimal_places=2, required=False, allow_null=True)


class JourneyTrackingDetailView(APIView):
    """Retrieve live, stale, or unavailable GPS state for a journey."""

    permission_classes = [permissions.AllowAny]

    def get(self, request, journey_id):
        journey = get_object_or_404(
            Journey.objects.select_related("bus", "route", "tracking_session__current_stop__bus_stop", "tracking_session__next_stop__bus_stop"),
            pk=journey_id,
            eligibility_status=Journey.EligibilityStatus.ELIGIBLE,
        )
        return Response(build_tracking_payload(journey, user=request.user))


class OperatorGPSIngestView(APIView):
    """Authorized GPS ingestion for Operators (own journeys) or Admins."""

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, journey_id):
        if request.user.role == UserRole.ADMIN:
            journey = get_object_or_404(Journey, pk=journey_id)
        elif request.user.role == UserRole.OPERATOR:
            journey = get_object_or_404(Journey, pk=journey_id, operator__owner=request.user)
        else:
            return Response({"detail": "Only authorized operators or admins may submit vehicle GPS."}, status=status.HTTP_403_FORBIDDEN)

        serializer = GPSIngestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        d = serializer.validated_data
        ingest_authorized_gps(
            journey=journey,
            latitude=float(d["latitude"]),
            longitude=float(d["longitude"]),
            speed_kmh=float(d["speed_kmh"]) if d.get("speed_kmh") is not None else None,
            accuracy_meters=float(d["accuracy_meters"]) if d.get("accuracy_meters") is not None else None,
            source_type=VehicleTrackingSession.SourceType.OPERATOR_GPS,
            is_demo=False,
        )
        return Response(build_tracking_payload(journey, user=request.user))
