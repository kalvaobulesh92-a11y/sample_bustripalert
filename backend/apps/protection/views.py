from rest_framework import generics, permissions
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsCustomer
from .models import AlertEvent, PassengerResponse
from .response_serializers import PassengerResponseCreateSerializer, PassengerResponseSerializer
from .response_services import record_passenger_response
from .serializers import AlertEventSerializer


class CustomerAlertHistoryView(generics.ListAPIView):
    serializer_class = AlertEventSerializer
    permission_classes = [permissions.IsAuthenticated, IsCustomer]

    def get_queryset(self):
        return AlertEvent.objects.filter(booking__customer=self.request.user).select_related("booking").order_by("-created_at")


class PassengerResponseView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsCustomer]

    def get(self, request, booking_id):
        responses = PassengerResponse.objects.filter(
            booking_id=booking_id,
            booking__customer=request.user,
        ).order_by("-created_at")
        return Response(PassengerResponseSerializer(responses, many=True).data)

    def post(self, request, booking_id):
        serializer = PassengerResponseCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        response, message = record_passenger_response(
            booking_id=booking_id,
            customer=request.user,
            action=serializer.validated_data["action"],
        )
        return Response({
            "response": PassengerResponseSerializer(response).data,
            "message": message,
        })
