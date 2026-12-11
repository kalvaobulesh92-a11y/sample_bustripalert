"""Booking, seat availability, seat hold, and simulated payment views."""

from django.shortcuts import get_object_or_404
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import UserRole
from apps.bookings.models import Booking, PaymentSimulation
from apps.bookings.serializers import (
    BookingCreateSerializer,
    BookingSerializer,
    PaymentSimulationSerializer,
    SeatHoldRequestSerializer,
)
from apps.bookings.services import (
    calculate_segment_fare,
    cancel_booking,
    create_booking_and_simulate_payment,
    create_seat_hold,
    expire_stale_holds,
    get_unavailable_seat_ids,
    validate_journey_stops,
)
from apps.journeys.models import Journey


class JourneySeatLayoutView(APIView):
    """Returns full seat map and real-time availability for a journey segment."""

    permission_classes = [permissions.AllowAny]

    def get(self, request, pk):
        journey = get_object_or_404(
            Journey.objects.select_related("bus", "route").prefetch_related("stops__bus_stop", "bus__seats"),
            pk=pk,
            eligibility_status=Journey.EligibilityStatus.ELIGIBLE,
        )
        if not journey.is_bookable:
            return Response(
                {
                    "journey_id": journey.id,
                    "is_bookable": False,
                    "source_provider": journey.source_provider,
                    "detail": "Official RTC seat layouts and seat availability are not retrieved or hosted by BusTripAlert.",
                    "seats": [],
                }
            )

        expire_stale_holds(journey)
        ordered_stops = list(journey.stops.order_by("stop_order"))
        if len(ordered_stops) < 2:
            return Response({"detail": "Journey stops not configured."}, status=status.HTTP_400_BAD_REQUEST)

        boarding_id = request.query_params.get("boarding_stop_id") or ordered_stops[0].bus_stop_id
        destination_id = request.query_params.get("destination_stop_id") or ordered_stops[-1].bus_stop_id
        try:
            boarding_id_int = int(boarding_id)
            destination_id_int = int(destination_id)
        except (TypeError, ValueError):
            return Response(
                {"detail": "Invalid boarding_stop_id or destination_stop_id."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        boarding_stop, destination_stop = validate_journey_stops(journey, boarding_id_int, destination_id_int)

        user_id = request.user.id if request.user.is_authenticated else None
        unavailable = get_unavailable_seat_ids(journey, boarding_stop, destination_stop, exclude_user_id=user_id)
        segment_fare = calculate_segment_fare(journey, boarding_stop, destination_stop)

        seats_data = []
        for seat in journey.bus.seats.filter(is_active=True).order_by("row_number", "column_position"):
            seats_data.append(
                {
                    "id": seat.id,
                    "seat_number": seat.seat_number,
                    "row_number": seat.row_number,
                    "column_position": seat.column_position,
                    "deck": seat.deck,
                    "seat_type": seat.seat_type,
                    "status": unavailable.get(seat.id, "AVAILABLE"),
                    "fare": float(segment_fare),
                }
            )

        return Response(
            {
                "journey_id": journey.id,
                "is_bookable": True,
                "seat_layout_type": journey.bus.seat_layout_type,
                "total_seats": journey.bus.total_seats,
                "segment_fare": float(segment_fare),
                "boarding_stop_id": boarding_stop.bus_stop_id,
                "destination_stop_id": destination_stop.bus_stop_id,
                "seats": seats_data,
            }
        )


class SeatHoldView(APIView):
    """Hold selected seats temporarily prior to simulated checkout."""

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        serializer = SeatHoldRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        d = serializer.validated_data
        hold_token, expires_at, seats = create_seat_hold(
            user=request.user,
            journey_id=d["journey_id"],
            seat_ids=d["seat_ids"],
            boarding_stop_id=d["boarding_stop_id"],
            destination_stop_id=d["destination_stop_id"],
        )
        return Response(
            {
                "hold_token": str(hold_token),
                "expires_at": expires_at,
                "held_seats": [s.seat_number for s in seats],
            },
            status=status.HTTP_201_CREATED,
        )


class BookingListCreateView(APIView):
    """List customer's own bookings or create a new booking with simulated payment."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        qs = (
            Booking.objects.filter(customer=request.user)
            .select_related(
                "customer",
                "journey",
                "journey__bus",
                "journey__operator",
                "boarding_stop__bus_stop",
                "destination_stop__bus_stop",
            )
            .prefetch_related("booked_seats__seat", "payments", "status_history")
        )
        status_filter = request.query_params.get("status")
        if status_filter:
            qs = qs.filter(status=status_filter.upper())
        return Response(BookingSerializer(qs, many=True).data)

    def post(self, request):
        from apps.internal_demo.models import DemoSession

        if request.user.role not in (UserRole.CUSTOMER, UserRole.DEMO):
            return Response(
                {"detail": "Only Customer or Demo accounts can create passenger bookings."},
                status=status.HTTP_403_FORBIDDEN,
            )

        serializer = BookingCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        d = serializer.validated_data
        demo_active = DemoSession.objects.filter(
            journey_id=d["journey_id"],
            status__in=[DemoSession.Status.CONFIGURED, DemoSession.Status.RUNNING, DemoSession.Status.PAUSED],
        ).exists()
        booking = create_booking_and_simulate_payment(
            customer=request.user,
            journey_id=d["journey_id"],
            boarding_stop_id=d["boarding_stop_id"],
            destination_stop_id=d["destination_stop_id"],
            passengers=d["passengers"],
            payment_method=d["payment_method"],
            hold_token=str(d["hold_token"]) if d.get("hold_token") else None,
            protection_enabled=d["protection_enabled"],
            simulate_failure=d["simulate_failure"],
            is_demo=(request.user.role == UserRole.DEMO or demo_active),
        )
        http_status = status.HTTP_201_CREATED if booking.status == Booking.Status.CONFIRMED else status.HTTP_402_PAYMENT_REQUIRED
        return Response(BookingSerializer(booking).data, status=http_status)


class BookingDetailView(APIView):
    """Retrieve a single booking belonging strictly to the authenticated customer (or ADMIN)."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, pk):
        if request.user.role == UserRole.ADMIN:
            booking = get_object_or_404(Booking, pk=pk)
        else:
            booking = get_object_or_404(Booking, pk=pk, customer=request.user)
        return Response(BookingSerializer(booking).data)


class BookingCancelView(APIView):
    """Cancel an eligible booking owned by the customer (or ADMIN)."""

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, pk):
        if request.user.role == UserRole.ADMIN:
            booking = get_object_or_404(Booking, pk=pk)
        else:
            booking = get_object_or_404(Booking, pk=pk, customer=request.user)
        reason = request.data.get("reason", "Cancelled by customer")
        updated = cancel_booking(booking, request.user, reason=reason)
        return Response(BookingSerializer(updated).data)


class CustomerPaymentHistoryView(generics.ListAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = PaymentSimulationSerializer

    def get_queryset(self):
        return PaymentSimulation.objects.filter(booking__customer=self.request.user).select_related("booking")
