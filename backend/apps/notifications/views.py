"""Views for notifications, simulated SMS centre, and simulated incoming call actions."""

from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.notifications.models import Notification, SimulatedCall, SimulatedSMS
from apps.notifications.serializers import (
    NotificationSerializer,
    SimulatedCallSerializer,
    SimulatedSMSSerializer,
)


class NotificationListView(generics.ListAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = NotificationSerializer

    def get_queryset(self):
        return Notification.objects.filter(recipient=self.request.user)


class NotificationMarkReadView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, pk=None):
        if pk:
            notif = get_object_or_404(Notification, pk=pk, recipient=request.user)
            notif.is_read = True
            notif.save(update_fields=["is_read"])
        else:
            Notification.objects.filter(recipient=request.user, is_read=False).update(is_read=True)
        return Response({"status": "ok"})


class SimulatedMessageCenterView(APIView):
    """Returns passenger's private simulated SMS and simulated call history."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        calls = SimulatedCall.objects.filter(recipient=request.user)[:50]
        sms_list = SimulatedSMS.objects.filter(recipient=request.user)[:50]
        return Response(
            {
                "calls": SimulatedCallSerializer(calls, many=True).data,
                "sms": SimulatedSMSSerializer(sms_list, many=True).data,
                "simulation_notice": "All calls and SMS messages are simulated inside BusTripAlert (₹0 telecom cost; no real PSTN/SMS sent).",
            }
        )


class SimulatedCallActionView(APIView):
    """Update simulated call lifecycle (ANSWER, MISS, COMPLETE) and optionally trigger passenger response."""

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, pk):
        from apps.protection.models import PassengerResponse
        from apps.protection.services import handle_passenger_response

        call = get_object_or_404(SimulatedCall, pk=pk, recipient=request.user)
        event = request.data.get("event", "").upper()
        now = timezone.now()

        if event == "ANSWER":
            call.status = SimulatedCall.Status.ANSWERED
            call.answered_at = now
            call.save(update_fields=["status", "answered_at"])
        elif event == "MISS":
            call.status = SimulatedCall.Status.MISSED
            call.completed_at = now
            call.save(update_fields=["status", "completed_at"])
        elif event == "COMPLETE":
            call.status = SimulatedCall.Status.COMPLETED
            call.completed_at = now
            passenger_action = request.data.get("passenger_action")
            if passenger_action:
                call.passenger_action = passenger_action
            call.save(update_fields=["status", "completed_at", "passenger_action"])
            if passenger_action and call.protection_session_id:
                handle_passenger_response(
                    protection_session=call.protection_session,
                    passenger=request.user,
                    action=passenger_action,
                    channel=request.data.get("channel", PassengerResponse.Channel.VOICE_SIM),
                    raw_text=request.data.get("raw_text", ""),
                )
        else:
            return Response({"detail": "Invalid call event. Use ANSWER, MISS, or COMPLETE."}, status=status.HTTP_400_BAD_REQUEST)

        return Response(SimulatedCallSerializer(call).data)
