"""Operator fleet & journey URLs."""

from django.urls import path
from apps.fleet.views import (
    BusTypeListView,
    OperatorBookingListView,
    OperatorBusDetailView,
    OperatorBusListCreateView,
    OperatorBusToggleActiveView,
    OperatorJourneyDetailView,
    OperatorJourneyListCreateView,
    OperatorProfileView,
)

urlpatterns = [
    path("profile/", OperatorProfileView.as_view(), name="operator-profile"),
    path("bus-types/", BusTypeListView.as_view(), name="operator-bus-types"),
    path("buses/", OperatorBusListCreateView.as_view(), name="operator-buses"),
    path("buses/<int:pk>/", OperatorBusDetailView.as_view(), name="operator-bus-detail"),
    path("buses/<int:pk>/toggle-active/", OperatorBusToggleActiveView.as_view(), name="operator-bus-toggle"),
    path("journeys/", OperatorJourneyListCreateView.as_view(), name="operator-journeys"),
    path("journeys/<int:pk>/", OperatorJourneyDetailView.as_view(), name="operator-journey-detail"),
    path("bookings/", OperatorBookingListView.as_view(), name="operator-bookings"),
]
