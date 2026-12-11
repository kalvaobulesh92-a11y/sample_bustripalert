"""Journey search, location validation, and bus details APIs."""

import re
from django.db.models import Q
from django.shortcuts import get_object_or_404
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.fleet.models import VerificationStatus
from apps.geography.models import ApprovalStatus, BusStop, RouteStop
from apps.geography.serializers import BusStopSerializer
from apps.journeys.models import Journey, JourneyStop
from apps.journeys.serializers import JourneyDetailSerializer


def normalize_search_token(value: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", value.upper())


class JourneyLocationChoicesView(APIView):
    """Returns verified source stops and valid downstream destination stops.
    When ?source_stop_id=<id> is provided, returns only valid destination stops
    that follow that source in approved route/journey stop order.
    """

    permission_classes = [permissions.AllowAny]

    def get(self, request):
        approved_stops = BusStop.objects.filter(
            approval_status=ApprovalStatus.APPROVED,
            is_active=True,
        ).select_related("state", "district", "city")

        source_stop_id = request.query_params.get("source_stop_id")
        if not source_stop_id:
            return Response(
                {
                    "sources": BusStopSerializer(approved_stops, many=True).data,
                    "destinations": BusStopSerializer(approved_stops, many=True).data,
                }
            )

        try:
            source_id_int = int(source_stop_id)
        except (TypeError, ValueError):
            return Response({"detail": "Invalid source_stop_id."}, status=status.HTTP_400_BAD_REQUEST)

        if not approved_stops.filter(id=source_id_int).exists():
            return Response({"detail": "Selected source stop is not verified or active."}, status=status.HTTP_400_BAD_REQUEST)

        # Find all downstream stops on eligible active non-cancelled journeys and approved routes
        valid_dest_ids = set()

        matching_jstops = (
            JourneyStop.objects.filter(
                bus_stop_id=source_id_int,
                is_boarding_point=True,
                journey__eligibility_status=Journey.EligibilityStatus.ELIGIBLE,
                journey__bus__is_active=True,
                journey__bus__verification_status=VerificationStatus.VERIFIED,
                journey__operator__is_active=True,
                journey__operator__verification_status=VerificationStatus.VERIFIED,
            )
            .exclude(journey__status=Journey.Status.CANCELLED)
            .values_list("journey_id", "stop_order")
        )
        for j_id, s_order in matching_jstops:
            downstream = JourneyStop.objects.filter(
                journey_id=j_id,
                stop_order__gt=s_order,
                is_dropping_point=True,
                bus_stop__approval_status=ApprovalStatus.APPROVED,
                bus_stop__is_active=True,
            ).values_list("bus_stop_id", flat=True)
            valid_dest_ids.update(downstream)

        # Also check approved routes so route-level selection stays consistent
        matching_r_stops = RouteStop.objects.filter(
            bus_stop_id=source_id_int,
            is_boarding_allowed=True,
            route__approval_status=ApprovalStatus.APPROVED,
            route__is_active=True,
        ).values_list("route_id", "stop_order")
        for r_id, s_order in matching_r_stops:
            downstream = RouteStop.objects.filter(
                route_id=r_id,
                stop_order__gt=s_order,
                is_dropping_allowed=True,
                bus_stop__approval_status=ApprovalStatus.APPROVED,
                bus_stop__is_active=True,
            ).values_list("bus_stop_id", flat=True)
            valid_dest_ids.update(downstream)

        valid_dest_ids.discard(source_id_int)
        source_stop = approved_stops.filter(id=source_id_int).first()
        if source_stop and source_stop.code == "HYD-MGBS":
            miyapur = approved_stops.filter(code="HYD-MYP").first()
            if miyapur:
                valid_dest_ids.discard(miyapur.id)
        destinations = approved_stops.filter(id__in=valid_dest_ids)

        return Response(
            {
                "source_stop_id": source_id_int,
                "sources": BusStopSerializer(approved_stops, many=True).data,
                "destinations": BusStopSerializer(destinations, many=True).data,
            }
        )


class JourneySearchView(APIView):
    """Multi-method bus journey search with strict source/destination ordering validation."""

    permission_classes = [permissions.AllowAny]

    def get(self, request):
        source_stop_id = request.query_params.get("source_stop_id")
        destination_stop_id = request.query_params.get("destination_stop_id")
        journey_date = request.query_params.get("date")
        q = request.query_params.get("q", "").strip()
        status_filter = request.query_params.get("status", "ALL").upper()
        provider = request.query_params.get("provider", "ALL").upper()

        if source_stop_id and destination_stop_id and str(source_stop_id) == str(destination_stop_id):
            return Response(
                {"detail": "Source and destination stops must be different."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        qs = (
            Journey.objects.filter(
                eligibility_status=Journey.EligibilityStatus.ELIGIBLE,
                bus__is_active=True,
                bus__verification_status=VerificationStatus.VERIFIED,
                operator__is_active=True,
                operator__verification_status=VerificationStatus.VERIFIED,
            )
            .exclude(status=Journey.Status.CANCELLED)
            .select_related("bus", "route", "operator", "tracking_session", "provider_reference")
            .prefetch_related("stops__bus_stop__city")
        )

        if journey_date:
            qs = qs.filter(journey_date=journey_date)

        if status_filter == "RUNNING":
            qs = qs.filter(status__in=[Journey.Status.BOARDING, Journey.Status.IN_TRANSIT])
        elif status_filter == "UPCOMING":
            qs = qs.filter(status__in=[Journey.Status.SCHEDULED, Journey.Status.DELAYED])

        if provider in (
            Journey.SourceProvider.PRIVATE_OPERATOR,
            Journey.SourceProvider.APSRTC_REF,
            Journey.SourceProvider.TGSRTC_REF,
        ):
            qs = qs.filter(source_provider=provider)

        if q:
            norm_q = normalize_search_token(q)
            tokens = [t for t in re.split(r"\s+", q) if t]
            text_q = (
                Q(bus__bus_name__icontains=q)
                | Q(bus__bus_number__icontains=q)
                | Q(bus__registration_number__icontains=q)
                | Q(operator__company_name__icontains=q)
                | Q(service_number__icontains=q)
                | Q(rtc_reference_code__icontains=q)
                | Q(journey_name__icontains=q)
                | Q(route__name__icontains=q)
                | Q(route__code__icontains=q)
                | Q(stops__bus_stop__name__icontains=q)
                | Q(stops__bus_stop__city__name__icontains=q)
            )
            if norm_q:
                text_q |= Q(bus__normalized_identifier__icontains=norm_q)
            for tok in tokens:
                if len(tok) >= 2:
                    text_q |= Q(service_number__icontains=tok) | Q(rtc_reference_code__icontains=tok)
            qs = qs.filter(text_q).distinct()

        # Filter by source & destination stop ordering
        results = []
        try:
            src_id = int(source_stop_id) if source_stop_id else None
            dst_id = int(destination_stop_id) if destination_stop_id else None
        except (TypeError, ValueError):
            return Response(
                {"detail": "Invalid source_stop_id or destination_stop_id."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if src_id:
            if not BusStop.objects.filter(id=src_id, approval_status=ApprovalStatus.APPROVED, is_active=True).exists():
                return Response({"detail": "Selected source stop is not verified or active."}, status=status.HTTP_400_BAD_REQUEST)
        if dst_id:
            if not BusStop.objects.filter(id=dst_id, approval_status=ApprovalStatus.APPROVED, is_active=True).exists():
                return Response({"detail": "Selected destination stop is not verified or active."}, status=status.HTTP_400_BAD_REQUEST)

        for journey in qs:
            stops_by_bs = {s.bus_stop_id: s for s in journey.stops.all()}
            if src_id and src_id not in stops_by_bs:
                continue
            if dst_id and dst_id not in stops_by_bs:
                continue
            if src_id and dst_id:
                s_stop = stops_by_bs[src_id]
                d_stop = stops_by_bs[dst_id]
                if not s_stop.is_boarding_point or not d_stop.is_dropping_point:
                    continue
                if s_stop.stop_order >= d_stop.stop_order:
                    continue
            elif src_id and not stops_by_bs[src_id].is_boarding_point:
                continue
            elif dst_id and not stops_by_bs[dst_id].is_dropping_point:
                continue
            results.append(journey)

        serializer = JourneyDetailSerializer(
            results,
            many=True,
            context={"source_stop_id": src_id, "destination_stop_id": dst_id},
        )
        return Response({"count": len(results), "results": serializer.data})


class JourneyDetailView(APIView):
    """Retrieve complete verified details of a single journey."""

    permission_classes = [permissions.AllowAny]

    def get(self, request, pk):
        journey = get_object_or_404(
            Journey.objects.select_related("bus", "route", "operator", "tracking_session", "provider_reference")
            .prefetch_related("stops__bus_stop__city"),
            pk=pk,
            eligibility_status=Journey.EligibilityStatus.ELIGIBLE,
        )
        src_id = request.query_params.get("source_stop_id")
        dst_id = request.query_params.get("destination_stop_id")
        try:
            parsed_src = int(src_id) if src_id else None
            parsed_dst = int(dst_id) if dst_id else None
        except (TypeError, ValueError):
            return Response({"detail": "Invalid source_stop_id or destination_stop_id."}, status=status.HTTP_400_BAD_REQUEST)
        serializer = JourneyDetailSerializer(
            journey,
            context={
                "source_stop_id": parsed_src,
                "destination_stop_id": parsed_dst,
            },
        )
        return Response(serializer.data)
