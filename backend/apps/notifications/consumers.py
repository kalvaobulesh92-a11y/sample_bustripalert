"""WebSocket consumer for real-time journey movement, protection alerts, and comms."""

import json
from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncWebsocketConsumer

from apps.accounts.models import UserRole
from apps.bookings.models import Booking
from apps.journeys.models import Journey


class JourneySyncConsumer(AsyncWebsocketConsumer):
    """Authenticates and joins user-private and authorized journey channels."""

    async def connect(self):
        user = self.scope.get("user")
        if not user or not user.is_authenticated:
            await self.close(code=4001)
            return

        self.user = user
        self.groups_joined = []

        # Every authenticated user gets their private user channel
        user_group = f"user_{user.id}"
        await self.channel_layer.group_add(user_group, self.channel_name)
        self.groups_joined.append(user_group)

        journey_id = self.scope["url_route"]["kwargs"].get("journey_id")
        if journey_id:
            allowed = await self.can_subscribe_journey(user, int(journey_id))
            if not allowed:
                await self.close(code=4003)
                return
            journey_group = f"journey_{journey_id}"
            await self.channel_layer.group_add(journey_group, self.channel_name)
            self.groups_joined.append(journey_group)

        await self.accept()
        await self.send(text_data=json.dumps({"type": "connection_established", "user_id": user.id}))

    async def disconnect(self, close_code):
        for group in getattr(self, "groups_joined", []):
            await self.channel_layer.group_discard(group, self.channel_name)

    async def receive(self, text_data=None, bytes_data=None):
        if text_data == "ping":
            await self.send(text_data=json.dumps({"type": "pong"}))

    async def broadcast_event(self, event):
        await self.send(text_data=json.dumps(event["payload"]))

    @database_sync_to_async
    def can_subscribe_journey(self, user, journey_id: int) -> bool:
        if user.role in (UserRole.ADMIN, UserRole.DEMO):
            return Journey.objects.filter(id=journey_id).exists()
        if user.role == UserRole.OPERATOR:
            return Journey.objects.filter(id=journey_id, operator__owner=user).exists()
        # Customers can subscribe to journeys they booked or public live tracking of eligible journeys
        if Booking.objects.filter(customer=user, journey_id=journey_id).exists():
            return True
        return Journey.objects.filter(id=journey_id, eligibility_status=Journey.EligibilityStatus.ELIGIBLE).exists()
