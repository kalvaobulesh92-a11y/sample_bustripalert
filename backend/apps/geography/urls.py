"""Geography API URLs."""

from django.urls import path
from apps.geography.views import (
    ApprovedBusStopListView,
    ApprovedPickupPointsView,
    ApprovedRouteDetailView,
    ApprovedRouteListView,
    CityListView,
    DistrictListView,
    LocalityListView,
    LocationDataSourceListView,
    MandalListView,
    OperatorCustomPickupCreateView,
    OperatorMyLocationRequestsView,
    OperatorPickupCoordinateUpdateView,
    RouteStopsByRouteView,
    SearchableLocationsView,
    StateListView,
    VerifiedLocationsOverviewView,
    VillageListView,
)

urlpatterns = [
    path("locations/", VerifiedLocationsOverviewView.as_view(), name="geography-locations"),
    path("states/", StateListView.as_view(), name="geography-states"),
    path("districts/", DistrictListView.as_view(), name="geography-districts"),
    path("cities/", CityListView.as_view(), name="geography-cities"),
    path("mandals/", MandalListView.as_view(), name="geography-mandals"),
    path("localities/", LocalityListView.as_view(), name="geography-localities"),
    path("villages/", VillageListView.as_view(), name="geography-villages"),
    path("stops/", ApprovedBusStopListView.as_view(), name="geography-stops"),
    path("pickup-points/", ApprovedPickupPointsView.as_view(), name="geography-pickup-points"),
    path("search/", SearchableLocationsView.as_view(), name="geography-search"),
    path("sources/", LocationDataSourceListView.as_view(), name="geography-sources"),
    path("routes/", ApprovedRouteListView.as_view(), name="geography-routes"),
    path("routes/<int:pk>/", ApprovedRouteDetailView.as_view(), name="geography-route-detail"),
    path("routes/<int:pk>/stops/", RouteStopsByRouteView.as_view(), name="geography-route-stops"),
    path("stops/custom-request/", OperatorCustomPickupCreateView.as_view(), name="geography-custom-request"),
    path(
        "stops/<int:stop_id>/request-coordinate-change/",
        OperatorPickupCoordinateUpdateView.as_view(),
        name="geography-coordinate-change",
    ),
    path("my-requests/", OperatorMyLocationRequestsView.as_view(), name="geography-my-requests"),
]
