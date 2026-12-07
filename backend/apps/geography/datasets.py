import json
import math
import re
from datetime import date, datetime
from pathlib import Path

from django.conf import settings
from django.db import transaction

from .models import Route, RouteDatasetImport, RouteStop, Stop


DATASET_FILES = {
    "locations": "hyderabad_locations.json",
    "routes": "hyderabad_routes.json",
    "route_stops": "hyderabad_route_stops.json",
    "gps": "gps_tracking_config.json",
}


class DatasetValidationError(ValueError):
    pass


def load_hyderabad_dataset(data_dir=None):
    data_dir = Path(data_dir or settings.BASE_DIR / "data")
    payloads = {}
    for key, filename in DATASET_FILES.items():
        path = data_dir / filename
        try:
            with path.open(encoding="utf-8") as file:
                payloads[key] = json.load(file)
        except FileNotFoundError as error:
            raise DatasetValidationError(f"Required dataset file is missing: {filename}") from error
        except json.JSONDecodeError as error:
            raise DatasetValidationError(f"{filename} is not valid JSON: {error}") from error
    return payloads


def _require(condition, message):
    if not condition:
        raise DatasetValidationError(message)


def _valid_coordinate(latitude, longitude):
    valid_number = lambda value: (
        isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)
    )
    return (
        valid_number(latitude)
        and valid_number(longitude)
        and -90 <= latitude <= 90
        and -180 <= longitude <= 180
    )


def _normalized_name(value):
    return re.sub(r"[\W_]+", "", value.casefold(), flags=re.UNICODE)


def _is_iso_date(value):
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        return False
    try:
        date.fromisoformat(value)
    except ValueError:
        return False
    return True


def _has_text(record, field):
    return isinstance(record.get(field), str) and bool(record[field].strip())


def validate_hyderabad_payloads(payloads):
    for key, root_key in (("locations", "locations"), ("routes", "routes"), ("route_stops", "route_stops")):
        _require(isinstance(payloads.get(key), dict), f"{key} dataset must be a JSON object.")
        _require(isinstance(payloads[key].get(root_key), list), f"{key} must contain a {root_key} array.")
        _require(isinstance(payloads[key].get("metadata"), dict), f"{key} dataset needs provenance metadata.")
    _require(isinstance(payloads.get("gps"), dict), "gps dataset must be a JSON object.")

    metadata = payloads["routes"]["metadata"]
    for field in ("dataset_id", "source_snapshot_date", "source_feed_version", "source_archive_sha256",
                  "source_url", "source_name", "source_type", "attribution", "license"):
        _require(_has_text(metadata, field),
                 f"Dataset provenance metadata needs {field}.")
    _require(_is_iso_date(metadata.get("source_snapshot_date")),
             "Dataset source_snapshot_date must use YYYY-MM-DD.")
    _require(bool(re.fullmatch(r"[a-fA-F0-9]{64}", metadata["source_archive_sha256"])),
             "Dataset source_archive_sha256 must be a SHA-256 hex digest.")
    _require(metadata["source_url"].startswith("https://"),
             "Dataset source_url must use HTTPS.")
    _require("Contains data provided by TGSRTC" in metadata["attribution"],
             "Dataset attribution must include the required TGSRTC attribution.")
    _require(metadata.get("records_are_field_surveyed") is False,
             "This GTFS-derived dataset must not claim field survey verification.")
    _require(
        all(payloads[key]["metadata"].get("dataset_id") == metadata["dataset_id"]
            for key in ("locations", "routes", "route_stops")),
        "Location, route, and route-stop metadata must identify the same dataset.",
    )

    locations = payloads["locations"]["locations"]
    routes = payloads["routes"]["routes"]
    route_stops = payloads["route_stops"]["route_stops"]
    location_by_id = {}
    for location in locations:
        _require(isinstance(location, dict), "Every location record must be a JSON object.")
        location_id = location.get("location_id")
        _require(isinstance(location_id, str) and location_id.strip(), "Every location needs a non-empty location_id.")
        _require(location_id not in location_by_id, f"Duplicate location_id: {location_id}")
        _require(not location_id.casefold().startswith("tgc-"),
                 f"Community-added location {location_id} is not allowed in this official-feed subset.")
        _require(isinstance(location.get("location_name"), str) and location["location_name"].strip(),
                 f"Location {location_id} needs a name.")
        for field in ("location_type", "data_source", "source_url", "license", "verification_status"):
            _require(_has_text(location, field), f"Location {location_id} needs {field}.")
        _require(location.get("source_type") == metadata["source_type"],
                 f"Location {location_id} has a source type inconsistent with dataset metadata.")
        for field in ("locality", "city", "district", "source_stop_description"):
            _require(location.get(field) is None or isinstance(location.get(field), str),
                     f"Location {location_id} has an invalid {field}.")
        _require(location.get("state") is None or isinstance(location.get("state"), str),
                 f"Location {location_id} has an invalid state.")
        _require(_is_iso_date(location.get("last_verified_at")),
                 f"Location {location_id} needs a valid last_verified_at date.")
        _require(location["source_url"].startswith("https://"),
                 f"Location {location_id} source_url must use HTTPS.")
        _require(_valid_coordinate(location.get("latitude"), location.get("longitude")),
                 f"Location {location_id} has invalid latitude/longitude.")
        location_by_id[location_id] = location

    route_by_id = {}
    route_paths = set()
    route_endpoint_names = set()
    route_source_ids = set()
    for route in routes:
        _require(isinstance(route, dict), "Every route record must be a JSON object.")
        route_id = route.get("route_id")
        _require(isinstance(route_id, str) and route_id.strip(), "Every route needs a non-empty route_id.")
        _require(route_id not in route_by_id, f"Duplicate route_id: {route_id}")
        source_id = route.get("source_location_id")
        destination_id = route.get("destination_location_id")
        _require(isinstance(source_id, str) and isinstance(destination_id, str),
                 f"Route {route_id} endpoint references must be strings.")
        _require(source_id in location_by_id, f"Route {route_id} has a missing source location.")
        _require(destination_id in location_by_id, f"Route {route_id} has a missing destination location.")
        _require(source_id != destination_id, f"Route {route_id} has identical source and destination.")
        ordered_ids = route.get("ordered_stop_ids")
        _require(isinstance(ordered_ids, list) and len(ordered_ids) >= 3,
                 f"Route {route_id} must have ordered source, intermediate, and destination stops.")
        _require(all(isinstance(stop_id, str) for stop_id in ordered_ids),
                 f"Route {route_id} stop references must be strings.")
        _require(all(stop_id in location_by_id for stop_id in ordered_ids),
                 f"Route {route_id} references a missing stop.")
        _require(len(ordered_ids) == len(set(ordered_ids)), f"Route {route_id} repeats a stop.")
        _require(ordered_ids[0] == source_id and ordered_ids[-1] == destination_id,
                 f"Route {route_id} stop order does not match its endpoints.")
        _require(isinstance(route.get("route_name"), str) and route["route_name"].strip(),
                 f"Route {route_id} needs a route name.")
        for field in ("route_short_name", "data_source", "source_url", "attribution", "license",
                      "verification_status"):
            _require(_has_text(route, field), f"Route {route_id} needs {field}.")
        _require(route.get("source_type") == metadata["source_type"],
                 f"Route {route_id} has a source type inconsistent with dataset metadata.")
        for field in ("last_updated_at", "last_verified_at"):
            _require(_is_iso_date(route.get(field)), f"Route {route_id} needs a valid {field} date.")
        _require(route["source_url"].startswith("https://"),
                 f"Route {route_id} source_url must use HTTPS.")
        for field in ("route_distance_km", "estimated_duration_minutes"):
            value = route.get(field)
            _require(
                value is None or (
                    isinstance(value, (int, float))
                    and not isinstance(value, bool)
                    and math.isfinite(value)
                    and value > 0
                    and (
                        field != "estimated_duration_minutes"
                        or isinstance(value, int)
                    )
                    and (
                        field != "route_distance_km"
                        or value < 1000000
                    )
                ),
                f"Route {route_id} has an invalid {field}.",
            )

        source_name = _normalized_name(location_by_id[source_id]["location_name"])
        destination_name = _normalized_name(location_by_id[destination_id]["location_name"])
        endpoint_key = (source_name, destination_name)
        path_key = tuple(_normalized_name(location_by_id[stop_id]["location_name"]) for stop_id in ordered_ids)
        _require(endpoint_key not in route_endpoint_names,
                 f"Duplicate route endpoints by location name: {source_name} -> {destination_name}")
        _require(path_key not in route_paths, f"Duplicate route path by stop names: {route_id}")
        route_endpoint_names.add(endpoint_key)
        route_paths.add(path_key)
        source_route_id = route.get("source_route_id")
        _require(isinstance(source_route_id, str) and source_route_id.strip(),
                 f"Route {route_id} needs its published source_route_id.")
        _require(not source_route_id.casefold().startswith("tgc-"),
                 f"Community-added route {source_route_id} is not allowed in this official-feed subset.")
        _require(source_route_id not in route_source_ids, f"Duplicate source_route_id: {source_route_id}")
        route_source_ids.add(source_route_id)

        geometry = route.get("route_geometry")
        if geometry is not None:
            _require(isinstance(geometry, dict), f"Route {route_id} geometry must be an object.")
            _require(geometry.get("type") == "LineString", f"Route {route_id} geometry must be a GeoJSON LineString.")
            coordinates = geometry.get("coordinates")
            _require(isinstance(coordinates, list) and len(coordinates) >= 2,
                     f"Route {route_id} geometry needs at least two points.")
            _require(all(
                isinstance(point, list) and len(point) == 2 and _valid_coordinate(point[1], point[0])
                for point in coordinates
            ), f"Route {route_id} geometry contains invalid coordinates.")
        route_by_id[route_id] = route

    grouped_stops = {}
    route_stop_keys = set()
    for route_stop in route_stops:
        _require(isinstance(route_stop, dict), "Every route-stop record must be a JSON object.")
        route_id = route_stop.get("route_id")
        stop_id = route_stop.get("stop_id")
        _require(isinstance(route_id, str) and isinstance(stop_id, str),
                 "Route-stop route and location references must be strings.")
        _require(route_id in route_by_id, f"Route stop references missing route {route_id}.")
        _require(stop_id in location_by_id, f"Route stop references missing location {stop_id}.")
        sequence = route_stop.get("stop_sequence")
        _require(isinstance(sequence, int) and not isinstance(sequence, bool) and sequence > 0,
                 f"Route {route_id} has an invalid stop_sequence.")
        key = (route_id, sequence)
        _require(key not in route_stop_keys, f"Route {route_id} repeats stop sequence {sequence}.")
        route_stop_keys.add(key)
        _require(route_stop.get("stop_name") == location_by_id[stop_id]["location_name"],
                 f"Route {route_id} has a stop name inconsistent with location {stop_id}.")
        for field in ("data_source", "source_type", "source_url", "verification_status"):
            _require(_has_text(route_stop, field), f"Route {route_id} stop {stop_id} needs {field}.")
        _require(route_stop["source_type"] == metadata["source_type"],
                 f"Route {route_id} stop {stop_id} has inconsistent source type.")
        _require(route_stop["source_url"].startswith("https://"),
                 f"Route {route_id} stop {stop_id} source_url must use HTTPS.")
        distance = route_stop.get("distance_from_previous_stop")
        _require(
            distance is None or (
                isinstance(distance, (int, float))
                and not isinstance(distance, bool)
                and math.isfinite(distance)
                and distance >= 0
            ),
            f"Route {route_id} stop {stop_id} has an invalid inter-stop distance.",
        )
        _require(_valid_coordinate(route_stop.get("latitude"), route_stop.get("longitude")),
                 f"Route {route_id} has an invalid coordinate for stop {stop_id}.")
        location = location_by_id[stop_id]
        _require(
            route_stop["stop_name"] == location["location_name"]
            and abs(route_stop["latitude"] - location["latitude"]) < 0.000001
            and abs(route_stop["longitude"] - location["longitude"]) < 0.000001,
            f"Route {route_id} stop data disagrees with location {stop_id}.",
        )
        grouped_stops.setdefault(route_id, []).append(route_stop)

    for route_id, route in route_by_id.items():
        stops = sorted(grouped_stops.get(route_id, []), key=lambda item: item["stop_sequence"])
        actual_ids = [item["stop_id"] for item in stops]
        _require(actual_ids == route["ordered_stop_ids"],
                 f"Route {route_id} ordered_stop_ids do not match its route-stop records.")
        _require([item["stop_sequence"] for item in stops] == list(range(1, len(stops) + 1)),
                 f"Route {route_id} stop_sequence values must be contiguous from 1.")

    gps = payloads["gps"]
    for field in (
        "gps_provider_type", "tracking_mode", "tracking_status",
    ):
        _require(_has_text(gps, field), f"GPS configuration needs {field}.")
    _require(
        isinstance(gps.get("gps_freshness_threshold_seconds"), int)
        and not isinstance(gps["gps_freshness_threshold_seconds"], bool)
        and gps["gps_freshness_threshold_seconds"] > 0,
        "GPS freshness threshold must be a positive number of seconds.",
    )
    _require(isinstance(gps.get("is_simulated"), bool) and isinstance(gps.get("is_real_gps"), bool),
             "GPS configuration must explicitly identify simulated and real GPS.")
    _require(not (gps["is_simulated"] and gps["is_real_gps"]),
             "GPS configuration cannot mark one position as both simulated and real.")
    timestamp = gps.get("last_gps_update_timestamp")
    if timestamp is not None:
        _require(isinstance(timestamp, str), "GPS timestamp must be an ISO-8601 string or null.")
        try:
            datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
        except ValueError as error:
            raise DatasetValidationError("GPS timestamp must be a valid ISO-8601 value.") from error
    if gps.get("tracking_status") == "GPS_UNAVAILABLE":
        _require(
            gps.get("last_known_latitude") is None
            and gps.get("last_known_longitude") is None
            and gps.get("authorized_vehicle_identifier") is None,
            "GPS_UNAVAILABLE configuration must not contain a vehicle or coordinates.",
        )
        _require(gps.get("journey_id") is None and gps.get("route_id") is None
                 and gps.get("last_gps_update_timestamp") is None
                 and gps.get("gps_provider_type") == "NONE"
                 and gps.get("is_simulated") is False and gps.get("is_real_gps") is False,
                 "GPS_UNAVAILABLE configuration cannot claim a journey, route, or active GPS mode.")
    return {
        "location_count": len(locations),
        "route_count": len(routes),
        "route_stop_count": len(route_stops),
        "geometry_count": sum(route.get("route_geometry") is not None for route in routes),
    }


def import_hyderabad_dataset(payloads):
    counts = validate_hyderabad_payloads(payloads)
    location_data = payloads["locations"]
    route_data = payloads["routes"]
    route_stop_data = payloads["route_stops"]
    metadata = route_data["metadata"]
    source_date = metadata["source_snapshot_date"]

    with transaction.atomic():
        stop_by_source_id = {}
        created_locations = 0
        updated_locations = 0
        for location in location_data["locations"]:
            external_id = f"TGSRTC:{location['location_id']}"
            stop, created = Stop.objects.update_or_create(
                external_id=external_id,
                defaults={
                    "name": location["location_name"],
                    "locality": location.get("locality") or "",
                    "source_description": location.get("source_stop_description") or "",
                    "latitude": location["latitude"],
                    "longitude": location["longitude"],
                    "source": location_data["metadata"]["source_name"],
                    "source_type": location_data["metadata"]["source_type"],
                    "source_url": location["source_url"],
                    "source_license": location["license"],
                    "verification_status": location["verification_status"],
                    "last_updated_at": source_date,
                    "last_verified_at": location["last_verified_at"],
                    "verified": True,
                },
            )
            stop_by_source_id[location["location_id"]] = stop
            if created:
                created_locations += 1
            else:
                updated_locations += 1

        created_routes = 0
        updated_routes = 0
        route_by_source_id = {}
        for route_data_item in route_data["routes"]:
            external_id = f"TGSRTC:{route_data_item['source_route_id']}"
            route, created = Route.objects.update_or_create(
                external_id=external_id,
                defaults={
                    "name": route_data_item["route_name"][:160],
                    "route_code": route_data_item.get("route_short_name", "")[:120],
                    "source": stop_by_source_id[route_data_item["source_location_id"]],
                    "destination": stop_by_source_id[route_data_item["destination_location_id"]],
                    "verified": True,
                    "source_attribution": route_data_item["attribution"][:200],
                    "source_type": metadata["source_type"],
                    "source_url": route_data_item["source_url"],
                    "source_license": route_data_item["license"],
                    "verification_status": route_data_item["verification_status"],
                    "route_geometry": route_data_item.get("route_geometry"),
                    "route_distance_km": route_data_item["route_distance_km"],
                    "estimated_duration_minutes": route_data_item["estimated_duration_minutes"],
                    "last_updated_at": route_data_item["last_updated_at"],
                    "last_verified_at": route_data_item["last_verified_at"],
                },
            )
            route_by_source_id[route_data_item["route_id"]] = route
            route.route_stops.all().delete()
            if created:
                created_routes += 1
            else:
                updated_routes += 1

        RouteStop.objects.bulk_create([
            RouteStop(
                route=route_by_source_id[item["route_id"]],
                stop=stop_by_source_id[item["stop_id"]],
                sequence=item["stop_sequence"],
            )
            for item in route_stop_data["route_stops"]
        ])
        RouteDatasetImport.objects.update_or_create(
            dataset_id=metadata["dataset_id"],
            defaults={
                "source_snapshot_date": source_date,
                "source_feed_version": metadata["source_feed_version"],
                "source_archive_sha256": metadata["source_archive_sha256"],
                "location_count": counts["location_count"],
                "route_count": counts["route_count"],
                "route_stop_count": counts["route_stop_count"],
                "geometry_count": counts["geometry_count"],
            },
        )
    return {
        **counts,
        "created_locations": created_locations,
        "updated_locations": updated_locations,
        "created_routes": created_routes,
        "updated_routes": updated_routes,
    }
