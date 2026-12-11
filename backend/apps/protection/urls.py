"""Protection Engine URLs."""

from django.urls import path
from apps.protection.views import (
    PassengerResponseCreateView,
    ProtectionBoardingStatusView,
    ProtectionDestinationStatusView,
    ProtectionSessionDetailView,
    ProtectionSessionListView,
)

urlpatterns = [
    path("sessions/", ProtectionSessionListView.as_view(), name="protection-sessions"),
    path("sessions/<int:pk>/", ProtectionSessionDetailView.as_view(), name="protection-session-detail"),
    path("boarding/", ProtectionBoardingStatusView.as_view(), name="protection-boarding"),
    path("destination/", ProtectionDestinationStatusView.as_view(), name="protection-destination"),
    path("responses/", PassengerResponseCreateView.as_view(), name="protection-responses"),
]
