"""Customer Support API views (isolated between production and demo)."""

import uuid
from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import UserRole
from apps.bookings.models import Booking
from apps.support.models import SupportMessage, SupportRequest, SupportStatusHistory
from apps.support.serializers import SupportMessageSerializer, SupportRequestSerializer


class SupportRequestListCreateView(APIView):
    """List own support requests or create a real support ticket."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        qs = (
            SupportRequest.objects.filter(user=request.user)
            .select_related("user", "booking", "journey")
            .prefetch_related("messages__sender", "status_history")
        )
        return Response(SupportRequestSerializer(qs, many=True).data)

    @transaction.atomic
    def post(self, request):
        subject = (request.data.get("subject") or "").strip()
        initial_message = (request.data.get("message") or "").strip()
        if not subject or not initial_message:
            return Response(
                {"detail": "Both subject and initial message are required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        booking_id = request.data.get("booking_id") or request.data.get("booking")
        booking = None
        if booking_id:
            booking = get_object_or_404(Booking, pk=booking_id, customer=request.user)

        is_demo = (request.user.role == UserRole.DEMO) or (booking.is_demo if booking else False)
        ticket = SupportRequest.objects.create(
            ticket_number=f"BTA-SUP-{uuid.uuid4().hex[:6].upper()}",
            user=request.user,
            booking=booking,
            journey_id=request.data.get("journey_id") or (booking.journey_id if booking else None),
            category=request.data.get("category", SupportRequest.Category.GENERAL),
            subject=subject,
            priority=request.data.get("priority", SupportRequest.Priority.NORMAL),
            status=SupportRequest.Status.OPEN,
            is_demo=is_demo,
        )
        SupportMessage.objects.create(
            support_request=ticket,
            sender=request.user,
            message=initial_message,
            is_staff_reply=False,
        )
        SupportStatusHistory.objects.create(
            support_request=ticket,
            previous_status="",
            new_status=SupportRequest.Status.OPEN,
            changed_by=request.user,
            note="Support ticket created",
        )
        return Response(SupportRequestSerializer(ticket).data, status=status.HTTP_201_CREATED)


class SupportRequestDetailView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, pk):
        if request.user.role == UserRole.ADMIN:
            ticket = get_object_or_404(SupportRequest, pk=pk)
        else:
            ticket = get_object_or_404(SupportRequest, pk=pk, user=request.user)
        return Response(SupportRequestSerializer(ticket).data)


class SupportMessageCreateView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, pk):
        if request.user.role == UserRole.ADMIN:
            ticket = get_object_or_404(SupportRequest, pk=pk)
        else:
            ticket = get_object_or_404(SupportRequest, pk=pk, user=request.user)

        text = (request.data.get("message") or "").strip()
        if not text:
            return Response({"message": "Message cannot be empty."}, status=status.HTTP_400_BAD_REQUEST)

        msg = SupportMessage.objects.create(
            support_request=ticket,
            sender=request.user,
            message=text,
            is_staff_reply=(request.user.role == UserRole.ADMIN),
        )
        return Response(SupportMessageSerializer(msg).data, status=status.HTTP_201_CREATED)
