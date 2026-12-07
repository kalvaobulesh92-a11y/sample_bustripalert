from django.urls import path

from .views import (
    DemoBusListView,
    DemoEligibilityStatusView,
    DemoJourneyListView,
    DemoScenarioControlView,
    DemoScenarioDetailView,
    DemoScenarioListCreateView,
)

urlpatterns = [
    path("eligibility/", DemoEligibilityStatusView.as_view(), name="internal-demo-eligibility"),
    path("buses/", DemoBusListView.as_view(), name="internal-demo-buses"),
    path("buses/<int:bus_id>/journeys/", DemoJourneyListView.as_view(), name="internal-demo-bus-journeys"),
    path("scenarios/", DemoScenarioListCreateView.as_view(), name="internal-demo-scenarios"),
    path("scenarios/<int:pk>/", DemoScenarioDetailView.as_view(), name="internal-demo-scenario-detail"),
    path("scenarios/<int:pk>/control/", DemoScenarioControlView.as_view(), name="internal-demo-scenario-control"),
]
