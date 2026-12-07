from django.contrib import admin
from django.db import connection
from django.urls import include, path
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from apps.accounts.admin_api import AdminDashboardView

@api_view(["GET"])
@permission_classes([AllowAny])
def health(request):
    with connection.cursor() as cursor:
        cursor.execute("SELECT 1")
    return Response({"status": "ok"})


urlpatterns = [
    path("admin/", admin.site.urls),
    path("health/", health),
    path("api/v1/auth/", include("apps.accounts.urls")),
    path("api/v1/admin/dashboard/", AdminDashboardView.as_view(), name="admin-dashboard"),
    path("api/v1/internal/demo/", include("apps.internal_demo.urls")),
    path("api/v1/customer/demo/", include("apps.internal_demo.customer_urls")),
    path("api/v1/", include("apps.geography.urls")),
    path("api/v1/", include("apps.journeys.urls")),
    path("api/v1/", include("apps.bookings.urls")),
    path("api/v1/", include("apps.tracking.urls")),
    path("api/v1/", include("apps.protection.urls")),
    path("api/v1/", include("apps.support.urls")),
]

from django.http import JsonResponse
from django.urls import path

def health_check(request):
    return JsonResponse({"status": "healthy"})

urlpatterns = [
    path("health/", health_check),
]