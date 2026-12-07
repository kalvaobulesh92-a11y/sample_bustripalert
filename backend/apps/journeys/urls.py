from django.urls import path

from apps.fleet.views import OperatorBusListCreateView, OperatorBusDetailView
from .views import (
    JourneyListView,
    OperatorJourneyDetailView,
    OperatorJourneyListCreateView,
    RTCJourneyCreateView,
    RTCFeedStatusView,
    RTCServiceSearchView,
)

urlpatterns = [
    path("journeys/", JourneyListView.as_view(), name="journeys"),
    path("operator/buses/", OperatorBusListCreateView.as_view(), name="operator-buses"),
    path("operator/buses/<int:pk>/", OperatorBusDetailView.as_view(), name="operator-bus-detail"),
    path("operator/journeys/", OperatorJourneyListCreateView.as_view(), name="operator-journeys"),
    path("operator/journeys/<int:pk>/", OperatorJourneyDetailView.as_view(), name="operator-journey-detail"),
    path("operator/rtc-services/", RTCServiceSearchView.as_view(), name="operator-rtc-services"),
    path("operator/rtc-feed-status/", RTCFeedStatusView.as_view(), name="operator-rtc-feed-status"),
    path("operator/rtc-journeys/", RTCJourneyCreateView.as_view(), name="operator-rtc-journeys"),
]
