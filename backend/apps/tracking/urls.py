from django.urls import path

from .views import GPSUpdateCreateView, OperatorGPSUpdateListView

urlpatterns = [
    path("tracking/updates/", GPSUpdateCreateView.as_view(), name="gps-update"),
    path("operator/tracking/", OperatorGPSUpdateListView.as_view(), name="operator-tracking"),
]
