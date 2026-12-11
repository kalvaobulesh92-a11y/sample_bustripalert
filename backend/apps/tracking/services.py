"""Provider-independent GPS distance, staleness, and route-progress calculations."""

import math
from decimal import Decimal
from django.conf import settings
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.journeys.models import Journey, JourneyStop
from apps.tracking.models import GPSLocation, VehicleTrackingSession


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance in kilometers between two WGS84 coordinates."""
    r = 6371.0
    p1 = math.radians(lat1)
    p2 = math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def validate_coordinates(lat: float, lng: float):
    if not (-90.0 <= lat <= 90.0) or not (-180.0 <= lng <= 180.0):
        raise ValidationError("GPS coordinates out of valid geographic bounds.")
    if lat == 0.0 and lng == 0.0:
        raise ValidationError("GPS coordinates (0, 0) are invalid.")


def compute_effective_tracking_status(session: VehicleTrackingSession) -> str:
    """Return LIVE, STALE, UNAVAILABLE, PAUSED, or COMPLETED based on last GPS age."""
    if session.tracking_status in (
        VehicleTrackingSession.TrackingStatus.COMPLETED,
        VehicleTrackingSession.TrackingStatus.PAUSED,
        VehicleTrackingSession.TrackingStatus.UNAVAILABLE,
    ):
        return session.tracking_status
    if not session.last_gps_at or session.current_latitude is None or session.current_longitude is None:
        return VehicleTrackingSession.TrackingStatus.UNAVAILABLE
    if session.is_demo:
        return session.tracking_status
    age_seconds = (timezone.now() - session.last_gps_at).total_seconds()
    if age_seconds > settings.GPS_STALE_THRESHOLD_SECONDS:
        return VehicleTrackingSession.TrackingStatus.STALE
    return VehicleTrackingSession.TrackingStatus.LIVE


def snap_position_to_journey_stops(journey: Journey, lat: float, lng: float):
    """Find nearest stop and determine current/next stop and progress percentage."""
    stops = list(journey.stops.select_related("bus_stop").order_by("stop_order"))
    if not stops:
        return None, None, 0, Decimal("0.00")

    nearest_idx = 0
    best_dist = float("inf")
    for idx, stop in enumerate(stops):
        d = haversine_km(lat, lng, float(stop.bus_stop.latitude), float(stop.bus_stop.longitude))
        if d < best_dist:
            best_dist = d
            nearest_idx = idx

    current_stop = stops[nearest_idx]
    next_stop = stops[nearest_idx + 1] if nearest_idx + 1 < len(stops) else None
    progress = Decimal(round((nearest_idx / max(len(stops) - 1, 1)) * 100, 2))
    return current_stop, next_stop, current_stop.stop_order, progress


@transaction.atomic
def ingest_authorized_gps(
    journey: Journey,
    latitude: float,
    longitude: float,
    speed_kmh: float | None = None,
    accuracy_meters: float | None = None,
    source_type: str = VehicleTrackingSession.SourceType.OPERATOR_GPS,
    is_demo: bool = False,
):
    """Record a validated GPS ping, update tracking state, broadcast, and run protection."""
    from apps.notifications.services import broadcast_to_journey
    from apps.protection.services import evaluate_journey_protection

    validate_coordinates(float(latitude), float(longitude))
    now = timezone.now()

    session, _ = VehicleTrackingSession.objects.select_for_update().get_or_create(journey=journey)
    current_stop, next_stop, current_order, progress = snap_position_to_journey_stops(
        journey, float(latitude), float(longitude)
    )

    GPSLocation.objects.create(
        tracking_session=session,
        latitude=latitude,
        longitude=longitude,
        speed_kmh=speed_kmh,
        accuracy_meters=accuracy_meters,
        source_type=source_type,
        is_valid=True,
        is_demo=is_demo,
        recorded_at=now,
    )

    session.source_type = source_type
    session.tracking_status = VehicleTrackingSession.TrackingStatus.LIVE
    session.current_latitude = latitude
    session.current_longitude = longitude
    session.speed_kmh = speed_kmh
    session.current_stop = current_stop
    session.next_stop = next_stop
    session.current_stop_order = current_order
    session.progress_percentage = progress
    session.last_gps_at = now
    session.is_demo = is_demo
    session.save()

    if journey.status == Journey.Status.SCHEDULED:
        journey.status = Journey.Status.IN_TRANSIT
        journey.save(update_fields=["status", "updated_at"])

    evaluate_journey_protection(journey)

    broadcast_to_journey(
        journey.id,
        {
            "type": "tracking_update",
            "journey_id": journey.id,
            "tracking_status": session.tracking_status,
            "latitude": float(latitude),
            "longitude": float(longitude),
            "current_stop_order": current_order,
            "current_stop_name": current_stop.bus_stop.name if current_stop else None,
            "next_stop_name": next_stop.bus_stop.name if next_stop else None,
            "progress_percentage": float(progress),
            "last_gps_at": now.isoformat(),
            "is_demo": is_demo,
        },
    )
    return session


def build_tracking_payload(journey: Journey, user=None) -> dict:
    """Build complete honest tracking payload including completed/remaining route geometry."""
    from apps.bookings.models import Booking

    session = getattr(journey, "tracking_session", None)
    stops = list(journey.stops.select_related("bus_stop").order_by("stop_order"))
    all_coords = [[float(s.bus_stop.latitude), float(s.bus_stop.longitude)] for s in stops]
    route_geom = journey.route.geometry if journey.route.geometry else all_coords

    if not session:
        effective_status = VehicleTrackingSession.TrackingStatus.UNAVAILABLE
        current_order = 0
    else:
        effective_status = compute_effective_tracking_status(session)
        current_order = session.current_stop_order

    completed_coords = []
    remaining_coords = []
    if current_order > 0 and stops:
        for s in stops:
            pt = [float(s.bus_stop.latitude), float(s.bus_stop.longitude)]
            if s.stop_order <= current_order:
                completed_coords.append(pt)
            if s.stop_order >= current_order:
                remaining_coords.append(pt)
        if session and session.current_latitude is not None and session.current_longitude is not None:
            bus_pt = [float(session.current_latitude), float(session.current_longitude)]
            if completed_coords:
                completed_coords.append(bus_pt)
            if remaining_coords:
                remaining_coords.insert(0, bus_pt)
    else:
        remaining_coords = route_geom

    passenger_points = None
    if user and user.is_authenticated:
        booking = (
            Booking.objects.filter(customer=user, journey=journey)
            .exclude(status=Booking.Status.CANCELLED)
            .select_related("boarding_stop__bus_stop", "destination_stop__bus_stop")
            .first()
        )
        if booking:
            passenger_points = {
                "booking_id": booking.id,
                "booking_reference": booking.booking_reference,
                "booking_status": booking.status,
                "boarding_stop": {
                    "id": booking.boarding_stop.bus_stop_id,
                    "name": booking.boarding_stop.bus_stop.name,
                    "stop_order": booking.boarding_stop.stop_order,
                    "latitude": float(booking.boarding_stop.bus_stop.latitude),
                    "longitude": float(booking.boarding_stop.bus_stop.longitude),
                },
                "destination_stop": {
                    "id": booking.destination_stop.bus_stop_id,
                    "name": booking.destination_stop.bus_stop.name,
                    "stop_order": booking.destination_stop.stop_order,
                    "latitude": float(booking.destination_stop.bus_stop.latitude),
                    "longitude": float(booking.destination_stop.bus_stop.longitude),
                },
            }

    return {
        "journey_id": journey.id,
        "journey_name": journey.journey_name,
        "journey_status": journey.status,
        "bus_name": journey.bus.bus_name,
        "registration_number": journey.bus.registration_number,
        "source_type": session.source_type if session else VehicleTrackingSession.SourceType.UNAVAILABLE,
        "tracking_status": effective_status,
        "current_latitude": float(session.current_latitude) if (session and session.current_latitude is not None) else None,
        "current_longitude": float(session.current_longitude) if (session and session.current_longitude is not None) else None,
        "speed_kmh": float(session.speed_kmh) if (session and session.speed_kmh is not None) else None,
        "current_stop_order": current_order,
        "current_stop_name": session.current_stop.bus_stop.name if (session and session.current_stop) else None,
        "next_stop_name": session.next_stop.bus_stop.name if (session and session.next_stop) else None,
        "progress_percentage": float(session.progress_percentage) if session else 0.0,
        "last_gps_at": session.last_gps_at.isoformat() if (session and session.last_gps_at) else None,
        "is_demo": session.is_demo if session else False,
        "route_geometry": route_geom,
        "route_geometry_status": journey.route.geometry_status,
        "completed_route": completed_coords,
        "remaining_route": remaining_coords,
        "stops": [
            {
                "id": s.id,
                "bus_stop_id": s.bus_stop_id,
                "stop_name": s.bus_stop.name,
                "stop_order": s.stop_order,
                "latitude": float(s.bus_stop.latitude),
                "longitude": float(s.bus_stop.longitude),
                "scheduled_arrival": s.scheduled_arrival.isoformat() if s.scheduled_arrival else None,
                "scheduled_departure": s.scheduled_departure.isoformat() if s.scheduled_departure else None,
            }
            for s in stops
        ],
        "passenger_points": passenger_points,
    }
