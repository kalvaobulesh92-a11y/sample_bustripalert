from datetime import datetime, timedelta, timezone
from math import isfinite


LIVE_GPS_MAX_AGE = timedelta(minutes=5)


def match_live_vehicle(service, vehicles, now=None):
    if service is None:
        return {"status": "NOT_SELECTED", "last_updated": None, "vehicle": None}
    if vehicles is None:
        return {"status": "LIVE_GPS_UNAVAILABLE", "last_updated": None, "vehicle": None}

    matching = [
        vehicle for vehicle in vehicles
        if (
            vehicle.get("trip_id") == service.external_trip_id
            or (
                service.external_service_id
                and vehicle.get("service_id") == service.external_service_id
                and vehicle.get("route_id") == service.external_route_id
            )
        )
    ]
    if len(matching) != 1:
        return {"status": "VEHICLE_NOT_MATCHED", "last_updated": None, "vehicle": None}

    vehicle = matching[0]
    timestamp = vehicle.get("recorded_at")
    try:
        recorded_at = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
    except (AttributeError, ValueError):
        return {"status": "STALE", "last_updated": timestamp, "vehicle": None}
    if recorded_at.tzinfo is None:
        recorded_at = recorded_at.replace(tzinfo=timezone.utc)

    now = now or datetime.now(timezone.utc)
    if recorded_at > now or now - recorded_at > LIVE_GPS_MAX_AGE:
        return {"status": "STALE", "last_updated": timestamp, "vehicle": None}
    try:
        latitude = float(vehicle["latitude"])
        longitude = float(vehicle["longitude"])
    except (KeyError, TypeError, ValueError):
        return {"status": "VEHICLE_NOT_MATCHED", "last_updated": timestamp, "vehicle": None}
    if (
        not isfinite(latitude)
        or not isfinite(longitude)
        or not -90 <= latitude <= 90
        or not -180 <= longitude <= 180
    ):
        return {"status": "VEHICLE_NOT_MATCHED", "last_updated": timestamp, "vehicle": None}
    return {
        "status": "FRESH",
        "last_updated": timestamp,
        "vehicle": vehicle,
    }
