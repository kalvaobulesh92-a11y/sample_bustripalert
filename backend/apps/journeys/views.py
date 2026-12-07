from datetime import date as date_class

from django.db import IntegrityError, transaction
from django.db.models import Prefetch, Q, Value
from django.db.models.functions import Lower, Replace
from django.utils import timezone
from rest_framework import generics, permissions, status
from rest_framework.exceptions import APIException, PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.journeys.integrations import integration_for
from apps.journeys.models import Journey, RTCFeed, RTCFeedImportAttempt, RTCService
from apps.journeys.permissions import OperatorOnly
from apps.tracking.models import GPSUpdate
from .serializers import (
    JourneyCreateSerializer,
    JourneySerializer,
    RTCJourneyCreateSerializer,
    RTCServiceSerializer,
)


class JourneyListView(generics.ListAPIView):
    serializer_class = JourneySerializer
    permission_classes = [permissions.AllowAny]

    def get_queryset(self):
        queryset = Journey.objects.select_related(
            "bus", "bus__operator", "created_by", "rtc_service__feed",
            "route", "route__source", "route__destination",
        ).prefetch_related(
            "route__route_stops__stop",
            "bookings",
            Prefetch(
                "gps_updates",
                queryset=GPSUpdate.objects.order_by("-recorded_at")[:1],
                to_attr="_ordered_gps_updates",
            ),
        )
        queryset = queryset.filter(
            Q(bus__verified=True, bus__active=True, bus__operator__is_active=True)
            | Q(
                bus__isnull=True,
                rtc_service__is_verified=True,
                rtc_service__is_active=True,
                rtc_service__feed__is_active=True,
                rtc_service__feed__rights_confirmed=True,
                created_by__is_active=True,
            ),
            route__verified=True,
            route__source__verified=True,
            route__destination__verified=True,
        ).exclude(route__route_stops__stop__verified=False)
        queryset = queryset.exclude(status__in=(Journey.Status.COMPLETED, Journey.Status.CANCELLED))
        now = timezone.now()
        queryset = queryset.filter(Q(status=Journey.Status.RUNNING) | Q(status=Journey.Status.SCHEDULED, departure_time__gt=now))

        source = self.request.query_params.get("source")
        destination = self.request.query_params.get("destination")
        date = self.request.query_params.get("date")
        search = self.request.query_params.get("query", "").strip()
        group = self.request.query_params.get("status_group")
        if source:
            normalized_source = "".join(source.casefold().split())
            queryset = queryset.annotate(
                normalized_route_source=Replace(
                    Replace(Lower("route__source__name"), Value(" "), Value("")),
                    Value("\t"),
                    Value(""),
                ),
            ).filter(normalized_route_source__contains=normalized_source)
        if destination:
            normalized_destination = "".join(destination.casefold().split())
            queryset = queryset.annotate(
                normalized_route_destination=Replace(
                    Replace(Lower("route__destination__name"), Value(" "), Value("")),
                    Value("\t"),
                    Value(""),
                ),
            ).filter(normalized_route_destination__contains=normalized_destination)
        if date:
            try:
                date_class.fromisoformat(date)
            except ValueError as error:
                raise ValidationError({"date": "Use the YYYY-MM-DD date format."}) from error
            queryset = queryset.filter(departure_time__date=date)
        if group == "running":
            queryset = queryset.filter(status=Journey.Status.RUNNING)
        elif group == "upcoming":
            queryset = queryset.filter(status=Journey.Status.SCHEDULED, departure_time__gt=timezone.now())
        elif group not in (None, "", "all"):
            raise ValidationError({"status_group": "Choose all, running, or upcoming."})
        if search:
            normalized_registration = search.lower().replace(" ", "").replace("-", "").replace(".", "")
            normalized_name = search.lower().replace(" ", "").replace("-", "")
            search_filter = (
                Q(bus__registration_number__icontains=search)
                | Q(bus__bus_name__icontains=search)
                | Q(bus__fleet_name__icontains=search)
                | Q(bus__operator__username__icontains=search)
                | Q(bus__operator__first_name__icontains=search)
                | Q(bus__operator__last_name__icontains=search)
                | Q(rtc_service__service_code__icontains=search)
                | Q(rtc_service__service_name__icontains=search)
                | Q(rtc_service__external_route_id__icontains=search)
                | Q(rtc_service__external_trip_id__icontains=search)
                | Q(created_by__username__icontains=search)
                | Q(created_by__first_name__icontains=search)
                | Q(created_by__last_name__icontains=search)
                | Q(route__name__icontains=search)
                | Q(route__route_code__icontains=search)
                | Q(route__source__name__icontains=search)
                | Q(route__destination__name__icontains=search)
            )
            queryset = queryset.annotate(
                normalized_registration=Replace(Replace(Replace(Lower("bus__registration_number"), Value(" "), Value("")), Value("-"), Value("")), Value("."), Value("")),
                normalized_name=Replace(Replace(Lower("bus__bus_name"), Value(" "), Value("")), Value("-"), Value("")),
                normalized_fleet=Replace(Replace(Lower("bus__fleet_name"), Value(" "), Value("")), Value("-"), Value("")),
                normalized_route_code=Replace(Replace(Lower("route__route_code"), Value(" "), Value("")), Value("-"), Value("")),
            )
            if normalized_registration:
                search_filter |= Q(normalized_registration__contains=normalized_registration)
            if normalized_name:
                search_filter |= Q(normalized_name__contains=normalized_name) | Q(normalized_fleet__contains=normalized_name)
            normalized_route = search.lower().replace(" ", "").replace("-", "")
            if normalized_route:
                search_filter |= Q(normalized_route_code__contains=normalized_route)
            queryset = queryset.filter(search_filter)
        return queryset.distinct()


class OperatorJourneyListCreateView(generics.ListCreateAPIView):
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        if not self.request.user.is_authenticated:
            raise PermissionDenied("Operator access is required.")
        if self.request.user.role != "operator":
            raise PermissionDenied("Operator access is required.")
        return Journey.objects.filter(
            Q(bus__operator=self.request.user) | Q(created_by=self.request.user, rtc_service__isnull=False)
        ).select_related(
            "bus", "rtc_service__feed", "route", "route__source", "route__destination",
        )

    def get_serializer_class(self):
        return JourneyCreateSerializer if self.request.method == "POST" else JourneySerializer

    def perform_create(self, serializer):
        serializer.save()


class OperatorJourneyDetailView(generics.RetrieveUpdateDestroyAPIView):
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        if self.request.user.role != "operator":
            raise PermissionDenied("Operator access is required.")
        return Journey.objects.filter(
            Q(bus__operator=self.request.user) | Q(created_by=self.request.user, rtc_service__isnull=False),
        ).select_related(
            "bus", "rtc_service__feed", "route", "route__source", "route__destination",
        ).prefetch_related("bookings", "gps_updates")

    def get_serializer_class(self):
        if self.request.method in ("PUT", "PATCH"):
            return JourneyCreateSerializer
        return JourneySerializer

    def perform_destroy(self, instance):
        if (
            instance.status != Journey.Status.SCHEDULED
            or instance.departure_time <= timezone.now()
            or instance.bookings.exists()
            or instance.gps_updates.exists()
        ):
            raise ValidationError("Only future scheduled journeys without booking or GPS history can be deleted.")
        instance.delete()


class RTCServiceSearchView(generics.ListAPIView):
    permission_classes = [permissions.IsAuthenticated, OperatorOnly]
    serializer_class = RTCServiceSerializer

    def get_queryset(self):
        provider = self.request.query_params.get("provider", "").upper()
        source_type = self.request.query_params.get(
            "source_type",
            RTCFeed.SourceType.OFFICIAL,
        ).upper()
        try:
            service = integration_for(provider)
        except ValueError as error:
            raise ValidationError({"provider": str(error)}) from error
        if source_type not in RTCFeed.SourceType.values:
            raise ValidationError({"source_type": "Choose OFFICIAL, AUTHORIZED, or COMMUNITY."})
        if not RTCFeed.objects.filter(
            provider=provider,
            source_type=source_type,
            is_active=True,
            rights_confirmed=True,
        ).exists():
            raise ProviderDatasetUnavailable(
                f"No active {source_type.lower()} {provider} service feed is imported."
            )
        if not service.search(source_type=source_type).exists():
            raise ProviderDatasetUnavailable(
                f"No active, verified {provider} services are available in the selected {source_type.lower()} feed."
            )
        return service.search(
            self.request.query_params.get("search", ""),
            source_type=source_type,
        )


class RTCFeedStatusView(APIView):
    permission_classes = [permissions.IsAuthenticated, OperatorOnly]

    def get(self, request):
        provider = request.query_params.get("provider", "").upper()
        source_type = request.query_params.get(
            "source_type",
            RTCFeed.SourceType.OFFICIAL,
        ).upper()
        try:
            integration = integration_for(provider)
        except ValueError as error:
            raise ValidationError({"provider": str(error)}) from error
        if source_type not in RTCFeed.SourceType.values:
            raise ValidationError({"source_type": "Choose OFFICIAL, AUTHORIZED, or COMMUNITY."})

        feed_filters = {
            "provider": provider,
            "source_type": source_type,
            "rights_confirmed": True,
        }
        latest_successful_feed = RTCFeed.objects.filter(**feed_filters).order_by(
            "-last_successful_update",
        ).first()
        active_feeds = RTCFeed.objects.filter(**feed_filters, is_active=True)
        latest_attempt = RTCFeedImportAttempt.objects.filter(
            provider=provider,
            source_type=source_type,
        ).first()
        record_count = RTCService.objects.filter(feed__in=active_feeds, is_active=True).count()
        verified_count = integration.search(source_type=source_type).filter(
            feed__in=active_feeds,
        ).count()

        if active_feeds.exists():
            if latest_attempt and latest_attempt.status == RTCFeedImportAttempt.Status.RUNNING:
                import_status = "IMPORTING"
                reason = "A feed import is currently running."
            elif latest_attempt and latest_attempt.status == RTCFeedImportAttempt.Status.FAILED:
                import_status = "DEGRADED" if verified_count else "FAILED"
                reason = latest_attempt.failure_reason
            elif verified_count:
                import_status = "READY"
                reason = ""
            elif record_count:
                import_status = "REVIEW_REQUIRED"
                reason = "Imported records are awaiting authorized verification."
            else:
                import_status = "EMPTY"
                reason = "The active feed contains no service records."
        elif latest_attempt and latest_attempt.status == RTCFeedImportAttempt.Status.FAILED:
            import_status = "FAILED"
            reason = latest_attempt.failure_reason
        elif latest_attempt and latest_attempt.status == RTCFeedImportAttempt.Status.RUNNING:
            import_status = "IMPORTING"
            reason = "A feed import is currently running."
        else:
            import_status = "UNAVAILABLE" if source_type == RTCFeed.SourceType.OFFICIAL else "NOT_IMPORTED"
            reason = self._missing_source_reason(provider, source_type)

        feed = active_feeds.order_by("-last_successful_update").first() or latest_successful_feed
        return Response({
            "provider": provider,
            "source_type": source_type,
            "source_name": feed.source_name if feed else self._source_name(provider, source_type),
            "import_status": import_status,
            "record_count": record_count,
            "verified_record_count": verified_count,
            "last_successful_update": (
                latest_successful_feed.last_successful_update if latest_successful_feed else None
            ),
            "reason_for_failure": reason,
            "source_url": feed.source_url if feed else "",
            "attribution": feed.attribution if feed else "",
            "license_name": feed.license_name if feed else "",
            "license_url": feed.license_url if feed else "",
            "data_as_of": feed.data_as_of if feed else None,
            "freshness_note": feed.freshness_note if feed else "",
            "source_notice": feed.source_notice if feed else "",
            "has_verified_services": verified_count > 0,
        })

    @staticmethod
    def _source_name(provider, source_type):
        return {
            RTCFeed.SourceType.OFFICIAL: f"{provider} official source",
            RTCFeed.SourceType.AUTHORIZED: f"Authorized {provider} third-party source",
            RTCFeed.SourceType.COMMUNITY: f"{provider} community source",
        }[source_type]

    @staticmethod
    def _missing_source_reason(provider, source_type):
        if provider == RTCFeed.Provider.APSRTC and source_type == RTCFeed.SourceType.OFFICIAL:
            return "Official APSRTC dataset unavailable: no verified official feed is currently imported."
        if source_type == RTCFeed.SourceType.COMMUNITY:
            return "No reviewed community dataset has been imported."
        return f"No active {source_type.lower()} {provider} feed is imported."


class RTCJourneyCreateView(APIView):
    permission_classes = [permissions.IsAuthenticated, OperatorOnly]

    def post(self, request):
        serializer = RTCJourneyCreateSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        try:
            with transaction.atomic():
                journey = serializer.save()
        except IntegrityError as error:
            if Journey.objects.filter(
                created_by=request.user,
                rtc_service=serializer.validated_data["rtc_service"],
                departure_time=serializer.validated_data["departure_at"],
            ).exists():
                raise ValidationError({"service": "You already created this RTC journey at that departure time."}) from error
            raise
        return Response(JourneySerializer(journey).data, status=status.HTTP_201_CREATED)


class ProviderDatasetUnavailable(APIException):
    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    default_detail = "No active verified provider dataset is available."
    default_code = "provider_dataset_unavailable"
