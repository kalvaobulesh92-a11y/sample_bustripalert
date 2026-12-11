"""WebSocket URL routing for BusTripAlert."""

from django.urls import re_path
from apps.notifications.consumers import JourneySyncConsumer

websocket_urlpatterns = [
    re_path(r"^ws/journey/(?P<journey_id>\d+)/$", JourneySyncConsumer.as_asgi()),
    re_path(r"^ws/notifications/$", JourneySyncConsumer.as_asgi()),
]
