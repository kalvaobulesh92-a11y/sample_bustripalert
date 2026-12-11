"""Support API URLs."""

from django.urls import path
from apps.support.views import (
    SupportMessageCreateView,
    SupportRequestDetailView,
    SupportRequestListCreateView,
)

urlpatterns = [
    path("", SupportRequestListCreateView.as_view(), name="support-list-create"),
    path("<int:pk>/", SupportRequestDetailView.as_view(), name="support-detail"),
    path("<int:pk>/messages/", SupportMessageCreateView.as_view(), name="support-messages"),
]
