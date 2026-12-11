"""Independent, failure-isolated provider adapters for TGSRTC and APSRTC.

Compliance rules (Phase 14):
- Never claim an official public API exists unless verified.
- Never fabricate provider endpoints or bypass authentication.
- Never retrieve, import, display, or use official RTC seat availability, seat layouts, or fares.
- Use permitted route, schedule, and stop references only, with clear source attribution.
"""

from dataclasses import dataclass
from django.conf import settings
import requests

from apps.journeys.models import Journey
from apps.rtc.models import RTCProviderSyncLog


@dataclass
class ProviderMetadataResult:
    provider: str
    status: str
    official_public_api_verified: bool
    source_url: str
    disclaimer: str
    reference_journeys_count: int
    error: str | None = None


class BaseRTCAdapter:
    provider_code: str = ""
    source_url: str = ""
    source_provider_choice: str = ""

    def check_provider_status(self, probe_network: bool = False) -> ProviderMetadataResult:
        raise NotImplementedError


class TGSRTCAdapter(BaseRTCAdapter):
    provider_code = "TGSRTC"
    source_url = settings.TGSRTC_OPEN_DATA_URL
    source_provider_choice = Journey.SourceProvider.TGSRTC_REF

    def check_provider_status(self, probe_network: bool = False) -> ProviderMetadataResult:
        ref_count = Journey.objects.filter(source_provider=self.source_provider_choice).count()
        error = None
        status_val = RTCProviderSyncLog.Status.UNAVAILABLE

        if probe_network:
            try:
                resp = requests.head(self.source_url, timeout=5, allow_redirects=True)
                if resp.status_code < 400:
                    status_val = RTCProviderSyncLog.Status.SUCCESS
            except Exception as exc:
                error = str(exc)
                status_val = RTCProviderSyncLog.Status.ERROR

        RTCProviderSyncLog.objects.create(
            provider=RTCProviderSyncLog.Provider.TGSRTC,
            status=status_val,
            source_url=self.source_url,
            records_checked=ref_count,
            message=(
                "TGSRTC open-data portal reference checked. Official GTFS/open-data route & stop references only; "
                "seat availability, layouts, and fares are not retrieved."
                if not error
                else f"TGSRTC probe failed independently: {error}"
            ),
        )

        return ProviderMetadataResult(
            provider="TGSRTC",
            status=status_val,
            official_public_api_verified=False,
            source_url=self.source_url,
            disclaimer=(
                "BusTripAlert is not an official TGSRTC booking platform. Reference routes/schedules are sourced "
                "from public open-data portals where available; seat availability and fares are not imported."
            ),
            reference_journeys_count=ref_count,
            error=error,
        )


class APSRTCAdapter(BaseRTCAdapter):
    provider_code = "APSRTC"
    source_url = settings.APSRTC_PORTAL_URL
    source_provider_choice = Journey.SourceProvider.APSRTC_REF

    def check_provider_status(self, probe_network: bool = False) -> ProviderMetadataResult:
        ref_count = Journey.objects.filter(source_provider=self.source_provider_choice).count()
        error = None
        status_val = RTCProviderSyncLog.Status.UNAVAILABLE

        if probe_network:
            try:
                resp = requests.head(self.source_url, timeout=5, allow_redirects=True)
                if resp.status_code < 400:
                    status_val = RTCProviderSyncLog.Status.SUCCESS
            except Exception as exc:
                error = str(exc)
                status_val = RTCProviderSyncLog.Status.ERROR

        RTCProviderSyncLog.objects.create(
            provider=RTCProviderSyncLog.Provider.APSRTC,
            status=status_val,
            source_url=self.source_url,
            records_checked=ref_count,
            message=(
                "APSRTC has no verified unauthenticated public booking/live API; "
                "BusTripAlert stores permitted route/schedule references only and never bypasses portal auth."
                if not error
                else f"APSRTC probe failed independently: {error}"
            ),
        )

        return ProviderMetadataResult(
            provider="APSRTC",
            status=status_val,
            official_public_api_verified=False,
            source_url=self.source_url,
            disclaimer=(
                "BusTripAlert is not an official APSRTC booking platform. No unauthenticated official APSRTC "
                "live API is claimed; only permitted route/schedule references are displayed."
            ),
            reference_journeys_count=ref_count,
            error=error,
        )
