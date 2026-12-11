"""Notifications & simulated messages URLs."""

from django.urls import path
from apps.notifications.views import (
    NotificationListView,
    NotificationMarkReadView,
    SimulatedCallActionView,
    SimulatedMessageCenterView,
)

urlpatterns = [
    path("notifications/", NotificationListView.as_view(), name="notifications-list"),
    path("notifications/read-all/", NotificationMarkReadView.as_view(), name="notifications-read-all"),
    path("notifications/<int:pk>/read/", NotificationMarkReadView.as_view(), name="notifications-read-one"),
    path("messages/", SimulatedMessageCenterView.as_view(), name="messages-center"),
    path("messages/calls/<int:pk>/action/", SimulatedCallActionView.as_view(), name="simulated-call-action"),
]
