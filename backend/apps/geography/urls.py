from django.urls import path

from .views import (
    HyderabadDatasetStatusView,
    VerifiedRouteDetailView,
    VerifiedRouteListView,
    VerifiedStopListView,
)

urlpatterns = [
    path("stops/", VerifiedStopListView.as_view(), name="verified-stops"),
    path("routes/", VerifiedRouteListView.as_view(), name="verified-routes"),
    path("routes/<int:pk>/", VerifiedRouteDetailView.as_view(), name="verified-route-detail"),
    path("hyderabad-dataset/status/", HyderabadDatasetStatusView.as_view(), name="hyderabad-dataset-status"),
]
