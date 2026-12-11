"""Tracking API URLs."""

from django.urls import path
from apps.tracking.views import JourneyTrackingDetailView, OperatorGPSIngestView

urlpatterns = [
    path("<int:journey_id>/", JourneyTrackingDetailView.as_view(), name="tracking-detail"),
    path("<int:journey_id>/ingest/", OperatorGPSIngestView.as_view(), name="tracking-ingest"),
]
