"""Platform Administration APIs protected strictly by ADMIN role."""

from django.db import transaction
from django.db.models import Count, Sum
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import generics, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import AuditLog, User, UserRole
from apps.accounts.permissions import IsAdminRole, log_audit
from apps.accounts.serializers import AuditLogSerializer, UserSummarySerializer
from apps.bookings.models import Booking, PaymentSimulation
from apps.bookings.serializers import BookingSerializer, PaymentSimulationSerializer
from apps.fleet.models import Bus, Operator, VerificationStatus
from apps.fleet.serializers import BusSerializer, OperatorSerializer
from apps.geography.models import ApprovalStatus, BusStop, LocationApproval, Route
from apps.geography.serializers import BusStopSerializer, LocationApprovalSerializer, RouteSerializer
from apps.journeys.models import Journey
from apps.journeys.serializers import JourneyDetailSerializer
from apps.support.models import SupportMessage, SupportRequest, SupportStatusHistory
from apps.support.serializers import SupportRequestSerializer


class AdminOverviewView(APIView):
    permission_classes = [IsAdminRole]

    def get(self, request):
        return Response(
            {
                "customers_count": User.objects.filter(role=UserRole.CUSTOMER).count(),
                "operators_count": Operator.objects.filter(operator_type=Operator.OperatorType.PRIVATE).count(),
                "pending_operators_count": Operator.objects.filter(verification_status=VerificationStatus.PENDING).count(),
                "buses_count": Bus.objects.count(),
                "pending_buses_count": Bus.objects.filter(verification_status=VerificationStatus.PENDING).count(),
                "pending_location_approvals": LocationApproval.objects.filter(status=ApprovalStatus.PENDING).count(),
                "active_journeys_count": Journey.objects.filter(
                    status__in=[Journey.Status.SCHEDULED, Journey.Status.BOARDING, Journey.Status.IN_TRANSIT]
                ).count(),
                "bookings_count": Booking.objects.filter(is_demo=False).count(),
                "open_support_tickets": SupportRequest.objects.filter(
                    is_demo=False, status__in=[SupportRequest.Status.OPEN, SupportRequest.Status.IN_PROGRESS]
                ).count(),
            }
        )


class AdminCustomerListView(generics.ListAPIView):
    permission_classes = [IsAdminRole]
    serializer_class = UserSummarySerializer

    def get_queryset(self):
        return User.objects.filter(role=UserRole.CUSTOMER).order_by("-date_joined")


class AdminCustomerToggleView(APIView):
    permission_classes = [IsAdminRole]

    def patch(self, request, pk):
        customer = get_object_or_404(User, pk=pk, role=UserRole.CUSTOMER)
        if "is_active" in request.data:
            customer.is_active = bool(request.data["is_active"])
        if "is_verified" in request.data:
            customer.is_verified = bool(request.data["is_verified"])
        customer.save()
        log_audit(
            request.user,
            "ADMIN_CUSTOMER_UPDATED",
            "User",
            customer.id,
            {"is_active": customer.is_active, "is_verified": customer.is_verified},
            request,
        )
        return Response(UserSummarySerializer(customer).data)


class AdminOperatorListView(APIView):
    permission_classes = [IsAdminRole]

    def get(self, request):
        ops = Operator.objects.select_related("owner").order_by("-created_at")
        return Response(OperatorSerializer(ops, many=True).data)

    @transaction.atomic
    def post(self, request):
        """Transactionally create a new OPERATOR user and linked Operator profile."""
        from django.contrib.auth.password_validation import validate_password

        email = (request.data.get("email") or "").strip().lower()
        phone = (request.data.get("phone_number") or "").strip()
        full_name = (request.data.get("full_name") or "").strip()
        password = request.data.get("password") or ""
        company_name = (request.data.get("company_name") or "").strip()
        license_number = (request.data.get("license_number") or "").strip()
        auto_verify = bool(request.data.get("auto_verify", False))

        if not email or not phone or not full_name or not password or not company_name:
            return Response(
                {"detail": "email, phone_number, full_name, password, and company_name are required."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if User.objects.filter(email=email).exists():
            return Response({"email": "A user with this email already exists."}, status=status.HTTP_400_BAD_REQUEST)
        if User.objects.filter(phone_number=phone).exists():
            return Response({"phone_number": "A user with this phone number already exists."}, status=status.HTTP_400_BAD_REQUEST)
        if Operator.objects.filter(company_name__iexact=company_name).exists():
            return Response({"company_name": "An operator with this company name already exists."}, status=status.HTTP_400_BAD_REQUEST)

        try:
            validate_password(password)
        except Exception as exc:
            return Response({"password": list(exc.messages)}, status=status.HTTP_400_BAD_REQUEST)

        user = User.objects.create_user(
            email=email,
            phone_number=phone,
            full_name=full_name,
            password=password,
            role=UserRole.OPERATOR,
            is_active=True,
            is_verified=auto_verify,
        )
        # Signal may have created a default Operator row; update it cleanly with requested company/license details
        operator, _ = Operator.objects.get_or_create(
            owner=user,
            defaults={
                "company_name": company_name,
                "operator_type": Operator.OperatorType.PRIVATE,
                "license_number": license_number,
                "contact_phone": phone,
                "contact_email": email,
                "verification_status": VerificationStatus.VERIFIED if auto_verify else VerificationStatus.PENDING,
                "verified_by": request.user if auto_verify else None,
                "verified_at": timezone.now() if auto_verify else None,
            },
        )
        operator.company_name = company_name
        operator.license_number = license_number
        operator.contact_phone = phone
        operator.contact_email = email
        operator.verification_status = VerificationStatus.VERIFIED if auto_verify else VerificationStatus.PENDING
        if auto_verify:
            operator.verified_by = request.user
            operator.verified_at = timezone.now()
        operator.save()

        log_audit(
            request.user,
            "ADMIN_OPERATOR_CREATED",
            "Operator",
            operator.id,
            {"company_name": operator.company_name, "verification_status": operator.verification_status},
            request,
        )
        return Response(OperatorSerializer(operator).data, status=status.HTTP_201_CREATED)


class AdminOperatorVerifyView(APIView):
    permission_classes = [IsAdminRole]

    def post(self, request, pk):
        operator = get_object_or_404(Operator, pk=pk)
        new_status = request.data.get("verification_status", "").upper()
        if new_status not in VerificationStatus.values:
            return Response({"detail": "Invalid verification_status."}, status=status.HTTP_400_BAD_REQUEST)
        operator.verification_status = new_status
        operator.verified_by = request.user
        operator.verified_at = timezone.now()
        operator.rejection_reason = request.data.get("rejection_reason", "")
        operator.save()
        if operator.owner:
            operator.owner.is_verified = (new_status == VerificationStatus.VERIFIED)
            operator.owner.save(update_fields=["is_verified"])
        log_audit(
            request.user,
            f"ADMIN_OPERATOR_{new_status}",
            "Operator",
            operator.id,
            {"company_name": operator.company_name},
            request,
        )
        return Response(OperatorSerializer(operator).data)


class AdminBusListView(generics.ListAPIView):
    permission_classes = [IsAdminRole]
    serializer_class = BusSerializer
    queryset = Bus.objects.select_related("operator", "bus_type").prefetch_related("seats").order_by("-created_at")


class AdminBusVerifyView(APIView):
    permission_classes = [IsAdminRole]

    def post(self, request, pk):
        bus = get_object_or_404(Bus, pk=pk)
        new_status = request.data.get("verification_status", "").upper()
        if new_status not in VerificationStatus.values:
            return Response({"detail": "Invalid verification_status."}, status=status.HTTP_400_BAD_REQUEST)
        bus.verification_status = new_status
        bus.verified_by = request.user
        bus.verified_at = timezone.now()
        bus.save()
        log_audit(request.user, f"ADMIN_BUS_{new_status}", "Bus", bus.id, {"bus_number": bus.bus_number}, request)
        return Response(BusSerializer(bus).data)


class AdminGeographyStopsView(APIView):
    permission_classes = [IsAdminRole]

    def get(self, request):
        stops = BusStop.objects.select_related("state", "district", "city").order_by("name")
        routes = Route.objects.select_related("origin_stop", "destination_stop").prefetch_related("stops__bus_stop__city")
        approvals = LocationApproval.objects.select_related("bus_stop", "requested_by").order_by("-created_at")
        return Response(
            {
                "stops": BusStopSerializer(stops, many=True).data,
                "routes": RouteSerializer(routes, many=True).data,
                "approvals": LocationApprovalSerializer(approvals, many=True).data,
            }
        )


class AdminLocationApprovalReviewView(APIView):
    permission_classes = [IsAdminRole]

    @transaction.atomic
    def post(self, request, pk):
        approval = get_object_or_404(LocationApproval, pk=pk)
        decision = request.data.get("decision", "").upper()
        if decision not in (ApprovalStatus.APPROVED, ApprovalStatus.REJECTED):
            return Response({"detail": "Decision must be APPROVED or REJECTED."}, status=status.HTTP_400_BAD_REQUEST)

        approval.status = decision
        approval.reviewed_by = request.user
        approval.review_notes = request.data.get("review_notes", "")
        approval.reviewed_at = timezone.now()
        approval.save()

        stop = approval.bus_stop
        if decision == ApprovalStatus.APPROVED:
            stop.name = approval.proposed_name
            stop.latitude = approval.proposed_latitude
            stop.longitude = approval.proposed_longitude
            if approval.proposed_address:
                stop.address = approval.proposed_address
            stop.approval_status = ApprovalStatus.APPROVED
            stop.approved_by = request.user
            stop.approved_at = timezone.now()
            stop.is_active = True
        else:
            stop.approval_status = ApprovalStatus.REJECTED
            stop.is_active = False
        stop.save()

        log_audit(
            request.user,
            f"ADMIN_LOCATION_{decision}",
            "LocationApproval",
            approval.id,
            {"bus_stop_id": stop.id, "stop_name": stop.name},
            request,
        )
        return Response(LocationApprovalSerializer(approval).data)


class AdminJourneyListView(APIView):
    permission_classes = [IsAdminRole]

    def get(self, request):
        journeys = (
            Journey.objects.select_related("bus", "route", "operator", "tracking_session")
            .prefetch_related("stops__bus_stop__city")
            .order_by("-journey_date", "-departure_datetime")
        )
        return Response(JourneyDetailSerializer(journeys, many=True).data)


class AdminJourneyEligibilityView(APIView):
    permission_classes = [IsAdminRole]

    def post(self, request, pk):
        journey = get_object_or_404(Journey, pk=pk)
        elig = request.data.get("eligibility_status", "").upper()
        if elig not in Journey.EligibilityStatus.values:
            return Response({"detail": "Invalid eligibility_status."}, status=status.HTTP_400_BAD_REQUEST)
        journey.eligibility_status = elig
        if "is_demo_eligible" in request.data:
            journey.is_demo_eligible = bool(request.data["is_demo_eligible"])
        journey.save()
        log_audit(request.user, "ADMIN_JOURNEY_ELIGIBILITY", "Journey", journey.id, {"eligibility": elig}, request)
        return Response(JourneyDetailSerializer(journey).data)


class AdminBookingListView(generics.ListAPIView):
    permission_classes = [IsAdminRole]
    serializer_class = BookingSerializer

    def get_queryset(self):
        return (
            Booking.objects.filter(is_demo=False)
            .select_related("customer", "journey__bus", "journey__operator", "boarding_stop__bus_stop", "destination_stop__bus_stop")
            .prefetch_related("booked_seats__seat", "payments", "status_history")
        )


class AdminPaymentListView(generics.ListAPIView):
    permission_classes = [IsAdminRole]
    serializer_class = PaymentSimulationSerializer

    def get_queryset(self):
        return PaymentSimulation.objects.filter(is_demo=False).select_related("booking")


class AdminSupportListView(generics.ListAPIView):
    permission_classes = [IsAdminRole]
    serializer_class = SupportRequestSerializer

    def get_queryset(self):
        return (
            SupportRequest.objects.filter(is_demo=False)
            .select_related("user", "booking", "journey")
            .prefetch_related("messages__sender", "status_history")
        )


class AdminSupportUpdateView(APIView):
    permission_classes = [IsAdminRole]

    @transaction.atomic
    def post(self, request, pk):
        ticket = get_object_or_404(SupportRequest, pk=pk, is_demo=False)
        new_status = request.data.get("status", ticket.status).upper()
        reply_text = (request.data.get("reply") or "").strip()

        if new_status != ticket.status:
            if new_status not in SupportRequest.Status.values:
                return Response({"detail": "Invalid ticket status."}, status=status.HTTP_400_BAD_REQUEST)
            prev = ticket.status
            ticket.status = new_status
            ticket.assigned_to = request.user
            ticket.save(update_fields=["status", "assigned_to", "updated_at"])
            SupportStatusHistory.objects.create(
                support_request=ticket,
                previous_status=prev,
                new_status=new_status,
                changed_by=request.user,
                note="Updated by Admin",
            )

        if reply_text:
            SupportMessage.objects.create(
                support_request=ticket,
                sender=request.user,
                message=reply_text,
                is_staff_reply=True,
            )

        log_audit(request.user, "ADMIN_SUPPORT_UPDATED", "SupportRequest", ticket.id, {"status": ticket.status}, request)
        return Response(SupportRequestSerializer(ticket).data)


class AdminReportsView(APIView):
    permission_classes = [IsAdminRole]

    def get(self, request):
        prod_bookings = Booking.objects.filter(is_demo=False)
        bookings_by_status = list(prod_bookings.values("status").annotate(count=Count("id")))
        sim_revenue = (
            PaymentSimulation.objects.filter(is_demo=False, status=PaymentSimulation.Status.SIMULATED_SUCCESS)
            .aggregate(total=Sum("amount"))["total"]
            or 0
        )
        journeys_by_provider = list(Journey.objects.values("source_provider").annotate(count=Count("id")))
        return Response(
            {
                "bookings_by_status": bookings_by_status,
                "simulated_payment_volume": float(sim_revenue),
                "journeys_by_provider": journeys_by_provider,
                "note": "All financial totals represent simulated test transactions only.",
            }
        )


class AdminAuditLogListView(generics.ListAPIView):
    permission_classes = [IsAdminRole]
    serializer_class = AuditLogSerializer
    queryset = AuditLog.objects.select_related("actor").all()
