"""Internal Demo Control URLs."""

from django.urls import path
from apps.internal_demo.views import (
    DemoSessionControlView,
    DemoSessionCreateView,
    DemoSessionDetailView,
    DemoSetupOptionsView,
)

urlpatterns = [
    path("setup-options/", DemoSetupOptionsView.as_view(), name="demo-setup-options"),
    path("sessions/", DemoSessionCreateView.as_view(), name="demo-session-create"),
    path("sessions/<int:pk>/", DemoSessionDetailView.as_view(), name="demo-session-detail"),
    path("sessions/<int:pk>/control/", DemoSessionControlView.as_view(), name="demo-session-control"),
]
