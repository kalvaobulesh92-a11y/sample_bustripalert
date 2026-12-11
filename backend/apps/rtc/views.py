"""RTC Provider metadata and reference schedule views."""

from dataclasses import asdict
from rest_framework import permissions
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsAdminRole
from apps.journeys.models import Journey
from apps.journeys.serializers import JourneyDetailSerializer
from apps.rtc.adapters import APSRTCAdapter, TGSRTCAdapter
from apps.rtc.models import RTCProviderSyncLog


class RTCProviderStatusView(APIView):
    """Returns independent status and disclaimers for APSRTC and TGSRTC adapters."""

    permission_classes = [permissions.AllowAny]

    def get(self, request):
        tgsrtc_adapter = TGSRTCAdapter()
        apsrtc_adapter = APSRTCAdapter()

        # Run each adapter independently so one failure cannot break the other
        results = {}
        for key, adapter in [("TGSRTC", tgsrtc_adapter), ("APSRTC", apsrtc_adapter)]:
            try:
                results[key] = asdict(adapter.check_provider_status(probe_network=False))
            except Exception as exc:
                results[key] = {"provider": key, "status": "ERROR", "error": str(exc)}

        return Response(
            {
                "providers": results,
                "platform_notice": (
                    "BusTripAlert is an independent journey protection platform and is NOT an official APSRTC or TGSRTC booking portal. "
                    "Official RTC seat layouts, seat availability, and fares are never scraped or fabricated."
                ),
            }
        )


class RTCReferenceJourneysView(APIView):
    """List verified RTC reference routes/schedules (strictly non-bookable on BusTripAlert)."""

    permission_classes = [permissions.AllowAny]

    def get(self, request):
        provider = request.query_params.get("provider", "").upper()
        qs = (
            Journey.objects.filter(
                source_provider__in=[Journey.SourceProvider.APSRTC_REF, Journey.SourceProvider.TGSRTC_REF],
                eligibility_status=Journey.EligibilityStatus.ELIGIBLE,
            )
            .select_related("bus", "route", "operator", "provider_reference", "tracking_session")
            .prefetch_related("stops__bus_stop__city")
        )
        if provider == "APSRTC":
            qs = qs.filter(source_provider=Journey.SourceProvider.APSRTC_REF)
        elif provider == "TGSRTC":
            qs = qs.filter(source_provider=Journey.SourceProvider.TGSRTC_REF)
        return Response(JourneyDetailSerializer(qs, many=True).data)


class RTCSyncTriggerView(APIView):
    """Admin-only endpoint to run an independent network check on RTC portals."""

    permission_classes = [IsAdminRole]

    def post(self, request):
        provider = request.data.get("provider", "ALL").upper()
        output = {}
        if provider in ("ALL", "TGSRTC"):
            try:
                output["TGSRTC"] = asdict(TGSRTCAdapter().check_provider_status(probe_network=True))
            except Exception as exc:
                output["TGSRTC"] = {"status": "ERROR", "error": str(exc)}
        if provider in ("ALL", "APSRTC"):
            try:
                output["APSRTC"] = asdict(APSRTCAdapter().check_provider_status(probe_network=True))
            except Exception as exc:
                output["APSRTC"] = {"status": "ERROR", "error": str(exc)}
        return Response(output)


class RTCSyncLogListView(APIView):
    permission_classes = [IsAdminRole]

    def get(self, request):
        logs = RTCProviderSyncLog.objects.all()[:50]
        return Response(
            [
                {
                    "id": log.id,
                    "provider": log.provider,
                    "status": log.status,
                    "source_url": log.source_url,
                    "records_checked": log.records_checked,
                    "message": log.message,
                    "created_at": log.created_at,
                }
                for log in logs
            ]
        )
