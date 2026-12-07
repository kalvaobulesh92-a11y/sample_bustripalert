from django.core.signing import BadSignature, Signer
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import generics, permissions, status
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsCustomer
from apps.journeys.models import Journey
from .models import Booking
from .serializers import (
    BookingCreateSerializer,
    BookingSerializer,
    OperatorBookingSerializer,
    TicketValidationSerializer,
)
from .services import create_booking


class BookingListCreateView(generics.ListCreateAPIView):
    permission_classes = [permissions.IsAuthenticated, IsCustomer]

    def get_queryset(self):
        return Booking.objects.filter(customer=self.request.user).select_related("journey", "journey__route")

    def get_serializer_class(self):
        return BookingCreateSerializer if self.request.method == "POST" else BookingSerializer

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        booking = create_booking(customer=request.user, validated_data=serializer.validated_data)
        return Response(BookingSerializer(booking).data, status=status.HTTP_201_CREATED)


class BookingDetailView(generics.RetrieveAPIView):
    permission_classes = [permissions.IsAuthenticated, IsCustomer]
    serializer_class = BookingSerializer

    def get_queryset(self):
        return Booking.objects.filter(customer=self.request.user).select_related("journey", "journey__route")


class OperatorBookingListView(generics.ListAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = OperatorBookingSerializer

    def get_queryset(self):
        if self.request.user.role != "operator":
            raise PermissionDenied("Operator access is required.")
        return Booking.objects.filter(
            Q(journey__bus__operator=self.request.user)
            | Q(journey__created_by=self.request.user, journey__rtc_service__isnull=False),
        ).select_related(
            "customer", "journey", "journey__route", "boarding_stop", "destination_stop",
        )


class OperatorTicketValidationView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        if request.user.role != "operator":
            raise PermissionDenied("Operator access is required.")
        serializer = TicketValidationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            ticket_code = Signer(salt="bustripalert.ticket").unsign(serializer.validated_data["ticket_payload"])
        except BadSignature as error:
            raise NotFound("Ticket is invalid or unavailable to this operator.") from error

        booking = Booking.objects.select_related("journey__route").filter(
            ticket_code=ticket_code,
        ).filter(
            Q(journey__bus__operator=request.user)
            | Q(journey__created_by=request.user, journey__rtc_service__isnull=False),
        ).first()
        if booking is None:
            raise NotFound("Ticket is invalid or unavailable to this operator.")
        valid = (
            booking.status == Booking.Status.CONFIRMED
            and booking.payment_status == Booking.PaymentStatus.SIMULATED
            and booking.journey.status not in (Journey.Status.CANCELLED, Journey.Status.COMPLETED)
        )
        return Response({
            "valid": valid,
            "ticket_code": str(booking.ticket_code),
            "seat_number": booking.seat_number,
            "journey_route": booking.journey.route.name,
            "departure_time": booking.journey.departure_time,
        })


class BookingCancelView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsCustomer]

    def post(self, request, pk):
        booking = get_object_or_404(Booking.objects.select_related("journey"), pk=pk, customer=request.user)
        if booking.status == Booking.Status.CANCELLED:
            return Response(BookingSerializer(booking).data)
        if booking.journey.departure_time <= timezone.now():
            raise ValidationError("This booking can no longer be cancelled online.")
        booking.status = Booking.Status.CANCELLED
        booking.save(update_fields=("status",))
        return Response(BookingSerializer(booking).data)


class SimulatePaymentView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsCustomer]

    @transaction.atomic
    def post(self, request, pk):
        booking = get_object_or_404(
            Booking.objects.select_for_update().select_related("journey"),
            pk=pk,
            customer=request.user,
        )
        if booking.status == Booking.Status.CONFIRMED and booking.payment_status == Booking.PaymentStatus.SIMULATED:
            return Response(BookingSerializer(booking).data)
        if booking.status != Booking.Status.PENDING_PAYMENT:
            raise ValidationError("Only a pending booking can use the payment simulator.")
        if booking.hold_expires_at <= timezone.now():
            booking.status = Booking.Status.CANCELLED
            booking.save(update_fields=("status",))
            return Response(
                {"detail": "The seat hold expired. Please select an available seat again."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        booking.status = Booking.Status.CONFIRMED
        booking.payment_status = Booking.PaymentStatus.SIMULATED
        booking.hold_expires_at = None
        booking.save(update_fields=("status", "payment_status", "hold_expires_at"))
        return Response(BookingSerializer(booking).data)
