from django.db.models import Q, Value
from django.db.models.functions import Lower, Replace

from apps.journeys.models import RTCService


class RTCIntegrationService:
    provider = None

    def search(self, query="", source_type="OFFICIAL"):
        services = RTCService.objects.filter(
            feed__provider=self.provider,
            feed__source_type=source_type,
            feed__is_active=True,
            feed__rights_confirmed=True,
            is_active=True,
            is_verified=True,
            route__verified=True,
            route__source__verified=True,
            route__destination__verified=True,
        ).exclude(
            route__route_stops__stop__verified=False,
        ).select_related(
            "feed", "route", "route__source", "route__destination",
        ).prefetch_related("route__route_stops__stop").distinct()
        query = query.strip()
        if query:
            search_fields = {
                "service_code": "service_code",
                "external_service_id": "external_service_id",
                "external_route_id": "external_route_id",
                "external_trip_id": "external_trip_id",
                "service_name": "service_name",
                "route_name": "route__name",
                "source_name": "route__source__name",
                "destination_name": "route__destination__name",
                "search_document": "search_document",
            }
            compact_query = "".join(query.casefold().split()).replace("-", "")
            services = services.annotate(**{
                f"compact_{name}": Replace(
                    Replace(Lower(field), Value(" "), Value("")),
                    Value("-"),
                    Value(""),
                )
                for name, field in search_fields.items()
            })
            search_filter = Q()
            for name, field in search_fields.items():
                search_filter |= Q(**{f"{field}__icontains": query})
                search_filter |= Q(**{f"compact_{name}__contains": compact_query})
            services = services.filter(search_filter)
        return services.order_by("service_code", "service_name", "pk")

    def live_vehicle_status(self, service):
        return {
            "status": "LIVE_GPS_UNAVAILABLE",
            "last_updated": None,
            "vehicle": None,
        }
