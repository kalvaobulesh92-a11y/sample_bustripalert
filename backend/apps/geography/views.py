import json
from pathlib import Path

from django.conf import settings
from django.db.models import Q, Value
from django.db.models.functions import Lower, Replace
from rest_framework import generics, permissions
from rest_framework.exceptions import ValidationError
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Route, RouteDatasetImport, RouteStop, Stop
from .serializers import RouteListSerializer, RouteSerializer, StopSerializer


class GeographyPagination(PageNumberPagination):
    page_size = 10
    page_size_query_param = "page_size"
    max_page_size = 1000


class VerifiedStopListView(generics.ListAPIView):
    serializer_class = StopSerializer
    permission_classes = [permissions.AllowAny]
    pagination_class = GeographyPagination
    queryset = Stop.objects.filter(verified=True).order_by("name")

    def get_queryset(self):
        queryset = Stop.objects.filter(verified=True).order_by("name")
        query = self.request.query_params.get("search", "").strip()
        if query:
            normalized_query = "".join(query.casefold().split())
            queryset = queryset.annotate(
                normalized_name=Replace(Replace(Lower("name"), Value(" "), Value("")), Value("\t"), Value("")),
                normalized_locality=Replace(Replace(Lower("locality"), Value(" "), Value("")), Value("\t"), Value("")),
            ).filter(
                Q(normalized_name__contains=normalized_query)
                | Q(normalized_locality__contains=normalized_query)
            )
        return queryset


class VerifiedRouteListView(generics.ListAPIView):
    serializer_class = RouteListSerializer
    permission_classes = [permissions.AllowAny]
    pagination_class = GeographyPagination

    def get_queryset(self):
        queryset = Route.objects.filter(
            verified=True, source__verified=True, destination__verified=True,
        ).exclude(route_stops__stop__verified=False).select_related("source", "destination").prefetch_related("route_stops__stop")
        source_id = self.request.query_params.get("source_id")
        destination_id = self.request.query_params.get("destination_id")
        if source_id:
            if not source_id.isdecimal() or int(source_id) < 1:
                raise ValidationError({"source_id": "Provide a positive stop ID."})
            queryset = queryset.filter(source_id=source_id)
        if destination_id:
            if not destination_id.isdecimal() or int(destination_id) < 1:
                raise ValidationError({"destination_id": "Provide a positive stop ID."})
            queryset = queryset.filter(destination_id=destination_id)
        source = self.request.query_params.get("source", "").strip()
        destination = self.request.query_params.get("destination", "").strip()
        if source:
            normalized = "".join(source.casefold().split())
            queryset = queryset.annotate(
                normalized_source=Replace(Replace(Lower("source__name"), Value(" "), Value("")), Value("\t"), Value("")),
            ).filter(normalized_source__contains=normalized)
        if destination:
            normalized = "".join(destination.casefold().split())
            queryset = queryset.annotate(
                normalized_destination=Replace(Replace(Lower("destination__name"), Value(" "), Value("")), Value("\t"), Value("")),
            ).filter(normalized_destination__contains=normalized)
        query = self.request.query_params.get("search", "").strip()
        if query:
            normalized = "".join(query.casefold().split())
            queryset = queryset.annotate(
                normalized_name=Replace(Replace(Lower("name"), Value(" "), Value("")), Value("\t"), Value("")),
                normalized_route_code=Replace(Replace(Lower("route_code"), Value(" "), Value("")), Value("\t"), Value("")),
                normalized_source=Replace(Replace(Lower("source__name"), Value(" "), Value("")), Value("\t"), Value("")),
                normalized_destination=Replace(Replace(Lower("destination__name"), Value(" "), Value("")), Value("\t"), Value("")),
            ).filter(
                Q(normalized_name__contains=normalized)
                | Q(normalized_route_code__contains=normalized)
                | Q(normalized_source__contains=normalized)
                | Q(normalized_destination__contains=normalized)
            )
        return queryset.distinct()


class VerifiedRouteDetailView(generics.RetrieveAPIView):
    serializer_class = RouteSerializer
    permission_classes = [permissions.AllowAny]
    queryset = Route.objects.filter(
        verified=True,
        source__verified=True,
        destination__verified=True,
    ).exclude(route_stops__stop__verified=False).select_related(
        "source", "destination",
    ).prefetch_related("route_stops__stop")


class HyderabadDatasetStatusView(APIView):
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        dataset_path = Path(settings.BASE_DIR) / "data" / "hyderabad_routes.json"
        metadata = {}
        available_counts = {"locations": 0, "routes": 0, "route_stops": 0}
        if dataset_path.is_file():
            with dataset_path.open(encoding="utf-8") as file:
                route_data = json.load(file)
            metadata = route_data.get("metadata", {})
            available_counts["routes"] = len(route_data.get("routes", []))
            for file_name, key in (
                ("hyderabad_locations.json", "locations"),
                ("hyderabad_route_stops.json", "route_stops"),
            ):
                path = dataset_path.parent / file_name
                if path.is_file():
                    with path.open(encoding="utf-8") as file:
                        available_counts[key] = len(json.load(file).get(key, []))

        dataset_id = metadata.get("dataset_id", "")
        imported = RouteDatasetImport.objects.filter(dataset_id=dataset_id).first() if dataset_id else None
        prefix = "TGSRTC:"
        database_counts = {
            "locations": Stop.objects.filter(external_id__startswith=prefix).count(),
            "routes": Route.objects.filter(external_id__startswith=prefix).count(),
            "route_stops": RouteStop.objects.filter(route__external_id__startswith=prefix).count(),
        }
        import_counts_match = imported and (
            database_counts["locations"] == imported.location_count
            and database_counts["routes"] == imported.route_count
            and database_counts["route_stops"] == imported.route_stop_count
        )
        import_status = "IMPORTED" if import_counts_match else (
            "INCONSISTENT" if imported else "NOT_IMPORTED"
        )
        if import_status == "IMPORTED":
            reason = "Static published GTFS route/schedule data is not live GPS. No authorized GPS provider is configured."
        elif import_status == "INCONSISTENT":
            reason = "Database record counts do not match the successful import record."
        else:
            reason = "Dataset files are present, but no database import has succeeded yet."
        return Response({
            "provider": "TGSRTC",
            "source_type": metadata.get("source_type", "OFFICIAL_GTFS_SUBSET_FROM_LICENSED_MIRROR"),
            "import_status": import_status,
            "source_name": metadata.get("source_name"),
            "source_url": metadata.get("source_url"),
            "official_data_url": metadata.get("official_data_url"),
            "attribution": metadata.get("attribution"),
            "license": metadata.get("license"),
            "source_snapshot_date": metadata.get("source_snapshot_date"),
            "verification_status": metadata.get("verification_status"),
            "records_are_field_surveyed": False,
            "available_file_counts": available_counts,
            "imported_counts": database_counts,
            "last_import_counts": {
                "locations": imported.location_count,
                "routes": imported.route_count,
                "route_stops": imported.route_stop_count,
                "routes_with_geometry": imported.geometry_count,
            } if imported else None,
            "last_successful_import": imported.last_imported_at if imported else None,
            "gps_status": "GPS_UNAVAILABLE",
            "reason": reason,
        })
