"""Root URL configuration for BusTripAlert."""

from django.contrib import admin
from django.db import connection
from django.http import JsonResponse
from django.urls import include, path
from django.utils import timezone
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView


def health_check(request):
    """Health check endpoint verifying app and database connectivity."""
    db_ok = True
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
    except Exception:
        db_ok = False
    status_code = 200 if db_ok else 503
    return JsonResponse(
        {
            "status": "ok" if db_ok else "degraded",
            "service": "BusTripAlert API",
            "database": "connected" if db_ok else "error",
            "timestamp": timezone.now().isoformat(),
        },
        status=status_code,
    )


urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/health/", health_check, name="health-check"),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
    path("api/auth/", include("apps.accounts.urls")),
    path("api/geography/", include("apps.geography.urls")),
    path("api/operator/", include("apps.fleet.urls")),
    path("api/journeys/", include("apps.journeys.urls")),
    path("api/bookings/", include("apps.bookings.urls")),
    path("api/seats/", include("apps.bookings.seat_urls")),
    path("api/tracking/", include("apps.tracking.urls")),
    path("api/protection/", include("apps.protection.urls")),
    path("api/", include("apps.notifications.urls")),
    path("api/support/", include("apps.support.urls")),
    path("api/rtc/", include("apps.rtc.urls")),
    path("api/admin/", include("apps.accounts.admin_urls")),
    path("api/internal/demo/", include("apps.internal_demo.urls")),
]
