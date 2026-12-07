from rest_framework import permissions
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.bookings.models import Booking
from apps.fleet.models import Bus
from apps.geography.models import Route
from apps.journeys.models import Journey, RTCService
from apps.support.models import SupportTicket

from .models import User


class IsPlatformAdmin(permissions.BasePermission):
    message = "Platform administrator access is required."

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.role == User.Role.ADMIN
        )


class AdminDashboardView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsPlatformAdmin]

    def get(self, request):
        return Response({
            "users": {
                "total": User.objects.count(),
                "customers": User.objects.filter(role=User.Role.CUSTOMER).count(),
                "operators": User.objects.filter(role=User.Role.OPERATOR).count(),
                "demo": User.objects.filter(role=User.Role.DEMO).count(),
            },
            "resources": {
                "buses_total": Bus.objects.count(),
                "buses_pending_verification": Bus.objects.filter(verified=False).count(),
                "routes_total": Route.objects.count(),
                "routes_pending_verification": Route.objects.filter(verified=False).count(),
                "rtc_services_total": RTCService.objects.count(),
                "rtc_services_pending_review": RTCService.objects.filter(is_verified=False).count(),
            },
            "journeys": {
                status: Journey.objects.filter(status=status).count()
                for status, _label in Journey.Status.choices
            },
            "bookings": {
                status: Booking.objects.filter(status=status).count()
                for status, _label in Booking.Status.choices
            },
            "support": {
                "open": SupportTicket.objects.filter(status=SupportTicket.Status.OPEN).count(),
                "in_progress": SupportTicket.objects.filter(status=SupportTicket.Status.IN_PROGRESS).count(),
            },
        })
