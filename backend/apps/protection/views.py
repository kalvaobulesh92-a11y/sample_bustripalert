"""Protection API views for passenger sessions, boarding/destination stages, responses, and AI assistant."""

from django.shortcuts import get_object_or_404
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.protection.models import AlertDispatchLog, PassengerResponse, ProtectionSession
from apps.protection.serializers import (
    AlertDispatchLogSerializer,
    PassengerResponseSerializer,
    ProtectionSessionSerializer,
)
from apps.protection.services import handle_passenger_response, interpret_assistant_text


class ProtectionSessionListView(APIView):
    """List protection sessions belonging strictly to the authenticated passenger."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        sessions = (
            ProtectionSession.objects.filter(passenger=request.user)
            .select_related(
                "booking",
                "journey__bus",
                "boarding_stop__bus_stop",
                "destination_stop__bus_stop",
            )
            .prefetch_related("alert_logs", "responses")
        )
        return Response(ProtectionSessionSerializer(sessions, many=True).data)


class ProtectionSessionDetailView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, pk):
        ps = get_object_or_404(ProtectionSession, pk=pk, passenger=request.user)
        return Response(ProtectionSessionSerializer(ps).data)


class ProtectionBoardingStatusView(APIView):
    """Return boarding alert stages and counts for passenger's active/latest protection sessions."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        sessions = ProtectionSession.objects.filter(passenger=request.user).prefetch_related("alert_logs")
        data = []
        for ps in sessions:
            boarding_logs = ps.alert_logs.filter(alert_category=AlertDispatchLog.Category.BOARDING)
            data.append(
                {
                    "protection_session_id": ps.id,
                    "booking_reference": ps.booking.booking_reference,
                    "boarding_status": ps.boarding_status,
                    "boarding_calls_sent": ps.boarding_calls_sent,
                    "boarding_sms_sent": ps.boarding_sms_sent,
                    "max_calls": 9,
                    "max_sms": 9,
                    "stages_dispatched": AlertDispatchLogSerializer(boarding_logs, many=True).data,
                }
            )
        return Response(data)


class ProtectionDestinationStatusView(APIView):
    """Return destination protection stages for passenger's protection sessions."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        sessions = ProtectionSession.objects.filter(passenger=request.user).prefetch_related("alert_logs")
        data = []
        for ps in sessions:
            dest_logs = ps.alert_logs.filter(alert_category=AlertDispatchLog.Category.DESTINATION)
            data.append(
                {
                    "protection_session_id": ps.id,
                    "booking_reference": ps.booking.booking_reference,
                    "destination_status": ps.destination_status,
                    "destination_calls_sent": ps.destination_calls_sent,
                    "destination_sms_sent": ps.destination_sms_sent,
                    "stages_dispatched": AlertDispatchLogSerializer(dest_logs, many=True).data,
                }
            )
        return Response(data)


class PassengerResponseCreateView(APIView):
    """Submit a passenger protection action or query the AI Assistant fallback."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        responses = PassengerResponse.objects.filter(passenger=request.user)[:50]
        return Response(PassengerResponseSerializer(responses, many=True).data)

    def post(self, request):
        ps_id = request.data.get("protection_session_id")
        booking_id = request.data.get("booking_id")
        if ps_id:
            ps = get_object_or_404(ProtectionSession, pk=ps_id, passenger=request.user)
        elif booking_id:
            ps = get_object_or_404(ProtectionSession, booking_id=booking_id, passenger=request.user)
        else:
            ps = (
                ProtectionSession.objects.filter(passenger=request.user)
                .exclude(destination_status=ProtectionSession.DestinationStatus.COMPLETED)
                .first()
            )
            if not ps:
                return Response(
                    {"detail": "No active protection session found."},
                    status=status.HTTP_404_NOT_FOUND,
                )

        action = request.data.get("action")
        raw_text = request.data.get("raw_text", "")
        channel = request.data.get("response_channel", PassengerResponse.Channel.CLICK_ACTION)

        if not action and raw_text:
            action = interpret_assistant_text(raw_text)
            channel = PassengerResponse.Channel.TEXT_INPUT
            if not action:
                return Response(
                    {
                        "interpreted_action": None,
                        "assistant_reply": (
                            "I can help with: I AM IN THE BUS, I AM COMING, I MISSED THE BUS, "
                            "PAUSE ALERTS, RESUME ALERTS, CANCEL REMINDERS, or HUMAN SUPPORT. "
                            "Please choose one of those actions."
                        ),
                    }
                )

        response_obj, updated_ps = handle_passenger_response(
            protection_session=ps,
            passenger=request.user,
            action=action,
            channel=channel,
            raw_text=raw_text,
        )
        return Response(
            {
                "response": PassengerResponseSerializer(response_obj).data,
                "protection_session": ProtectionSessionSerializer(updated_ps).data,
            },
            status=status.HTTP_201_CREATED,
        )
