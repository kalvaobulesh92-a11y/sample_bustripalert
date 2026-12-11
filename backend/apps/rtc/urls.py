"""RTC Reference Integration URLs."""

from django.urls import path
from apps.rtc.views import (
    RTCProviderStatusView,
    RTCReferenceJourneysView,
    RTCSyncLogListView,
    RTCSyncTriggerView,
)

urlpatterns = [
    path("status/", RTCProviderStatusView.as_view(), name="rtc-status"),
    path("references/", RTCReferenceJourneysView.as_view(), name="rtc-references"),
    path("sync/", RTCSyncTriggerView.as_view(), name="rtc-sync"),
    path("logs/", RTCSyncLogListView.as_view(), name="rtc-logs"),
]
