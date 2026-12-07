from django.urls import path

from .views import GPSUpdateCreateView

urlpatterns = [
    path("tracking/updates/", GPSUpdateCreateView.as_view(), name="gps-update"),
]
