import csv
import hashlib
import io
import json
import zipfile
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from urllib.parse import urlparse

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from django.utils.dateparse import parse_date

from apps.geography.models import Route, RouteStop, Stop
from apps.journeys.models import RTCFeed, RTCFeedImportAttempt, RTCService


TGSRTC_OPEN_DATA_URL = "https://www.tgsrtc.telangana.gov.in/open-data"
TGSRTC_ATTRIBUTION = "Contains data provided by TGSRTC"
MAX_GTFS_ZIP_SIZE = 250 * 1024 * 1024
MAX_GTFS_MEMBER_SIZE = 100 * 1024 * 1024
GTFS_WEEKDAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")


def file_version(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def start_import_attempt(*, provider, source_type, source_name="", source_url=""):
    return RTCFeedImportAttempt.objects.create(
        provider=provider,
        source_type=source_type,
        source_name=source_name,
        source_url=source_url,
    )


def mark_import_succeeded(attempt, *, feed, record_count):
    attempt.version = feed.version
    attempt.record_count = record_count
    attempt.status = RTCFeedImportAttempt.Status.SUCCEEDED
    attempt.completed_at = timezone.now()
    attempt.save(update_fields=("version", "record_count", "status", "completed_at"))


def mark_import_failed(attempt, reason):
    attempt.status = RTCFeedImportAttempt.Status.FAILED
    attempt.failure_reason = reason[:4000]
    attempt.completed_at = timezone.now()
    attempt.save(update_fields=("status", "failure_reason", "completed_at"))


def import_authorized_services(
    *,
    provider,
    version,
    source_url,
    attribution,
    entries,
    rights_confirmed,
    verified,
    source_type=RTCFeed.SourceType.OFFICIAL,
    source_name="",
    license_name="",
    license_url="",
    data_as_of=None,
    freshness_note="",
):
    parsed_url = urlparse(source_url)
    if parsed_url.scheme != "https" or not parsed_url.netloc:
        raise ValueError("An HTTPS source URL is required.")
    if not attribution.strip():
        raise ValueError("A source attribution statement is required.")
    if not rights_confirmed:
        raise ValueError("Confirm that the feed's access and data-use terms permit import.")
    if not entries:
        raise ValueError("The feed contains no service records.")
    if any(not isinstance(entry, dict) for entry in entries):
        raise ValueError("Every feed service record must be an object.")
    if provider not in RTCFeed.Provider.values:
        raise ValueError("The feed provider must be APSRTC or TGSRTC.")
    if source_type not in RTCFeed.SourceType.values:
        raise ValueError("The source type must be official, authorized, or community.")
    if source_type == RTCFeed.SourceType.COMMUNITY:
        if provider != RTCFeed.Provider.APSRTC:
            raise ValueError("Community GTFS sources are only configured for APSRTC.")
        if not source_name.strip() or not license_name.strip() or not license_url.strip():
            raise ValueError("Community imports require a source name and explicit license name and URL.")
        if not freshness_note.strip():
            raise ValueError("Community imports require a freshness review note.")
        parsed_license_url = urlparse(license_url)
        if parsed_license_url.scheme != "https" or not parsed_license_url.netloc:
            raise ValueError("The community data license URL must use HTTPS.")
    trip_ids = [str(entry.get("trip_id", "")).strip() for entry in entries]
    if not all(trip_ids) or len(trip_ids) != len(set(trip_ids)):
        raise ValueError("Every service needs a unique trip identifier within its feed.")
    string_fields = {
        "service_id": 120,
        "service_name": 240,
        "route_id": 160,
        "trip_id": 160,
        "route_name": 160,
    }
    for entry in entries:
        for field, max_length in string_fields.items():
            value = entry.get(field)
            if not isinstance(value, str) or not value.strip() or len(value.strip()) > max_length:
                raise ValueError(f"A service needs a valid {field} no longer than {max_length} characters.")
        schedule_id = entry.get("schedule_id", "")
        if not isinstance(schedule_id, str) or len(schedule_id.strip()) > 160:
            raise ValueError("A service has an invalid schedule identifier.")
        if not isinstance(entry.get("stops"), list) or not isinstance(entry.get("calendar"), dict):
            raise ValueError("A service needs an ordered stop list and service calendar.")

    with transaction.atomic():
        existing_feed = RTCFeed.objects.filter(
            provider=provider,
            source_type=source_type,
            version=version,
        ).first()
        if existing_feed:
            RTCFeed.objects.filter(
                provider=provider,
                source_type=source_type,
            ).exclude(pk=existing_feed.pk).update(is_active=False)
            RTCFeed.objects.filter(pk=existing_feed.pk).update(
                source_name=source_name.strip(),
                source_url=source_url,
                attribution=attribution.strip(),
                license_name=license_name.strip(),
                license_url=license_url,
                data_as_of=data_as_of,
                freshness_note=freshness_note.strip(),
                rights_confirmed=True,
                last_successful_update=timezone.now(),
                is_active=True,
            )
            existing_feed.refresh_from_db()
            return existing_feed, existing_feed.services.count()

        RTCFeed.objects.filter(
            provider=provider,
            source_type=source_type,
            is_active=True,
        ).update(is_active=False)
        feed = RTCFeed.objects.create(
            provider=provider,
            source_type=source_type,
            source_name=source_name.strip(),
            version=version,
            source_url=source_url,
            attribution=attribution.strip(),
            license_name=license_name.strip(),
            license_url=license_url,
            data_as_of=data_as_of,
            freshness_note=freshness_note.strip(),
            rights_confirmed=True,
        )
        stop_cache = {}
        route_cache = {}
        services = []

        for entry in entries:
            stops = entry["stops"]
            if not isinstance(stops, list) or len(stops) < 2:
                raise ValueError(f"Service {entry['service_id']} must contain at least two ordered stops.")
            if not isinstance(entry.get("geometry", []), list):
                raise ValueError(f"Service {entry['service_id']} has an invalid route geometry.")

            imported_stops = []
            normalized_stop_times = []
            for sequence, item in enumerate(stops, start=1):
                if not isinstance(item, dict):
                    raise ValueError(f"Service {entry['service_id']} contains an invalid stop record.")
                external_stop_id = str(item.get("id", "")).strip()
                stop_name = item.get("name")
                if not external_stop_id or not isinstance(stop_name, str) or not stop_name.strip():
                    raise ValueError(f"Service {entry['service_id']} contains a stop without an identifier or name.")
                if len(external_stop_id) > 120 or len(stop_name.strip()) > 160:
                    raise ValueError(f"Service {entry['service_id']} contains an oversized stop identifier or name.")
                stop_cache_key = (provider, version, external_stop_id)
                stop = stop_cache.get(stop_cache_key)
                if stop is None:
                    source_reference = f"{provider} feed {version[:12]} stop {external_stop_id}"[:200]
                    stop, _ = Stop.objects.get_or_create(
                        source=source_reference,
                        defaults={
                            "name": stop_name.strip(),
                            "locality": str(item.get("locality", "")).strip()[:160],
                            "latitude": _coordinate(item.get("latitude"), -90, 90),
                            "longitude": _coordinate(item.get("longitude"), -180, 180),
                            "verified": verified,
                        },
                    )
                    stop_cache[stop_cache_key] = stop
                imported_stops.append(stop)
                normalized_stop_times.append({
                    "sequence": sequence,
                    "stop_id": external_stop_id,
                    "name": stop.name,
                    "locality": stop.locality,
                    "latitude": str(stop.latitude) if stop.latitude is not None else None,
                    "longitude": str(stop.longitude) if stop.longitude is not None else None,
                    "arrival_time": _normalize_schedule_time(item.get("arrival_time")),
                    "departure_time": _normalize_schedule_time(item.get("departure_time")),
                })

            route_key = (
                entry["route_id"],
                tuple(stop.pk for stop in imported_stops),
            )
            route = route_cache.get(route_key)
            if route is None:
                route_name = str(entry["route_name"]).strip()[:160]
                route = Route.objects.create(
                    name=route_name,
                    source=imported_stops[0],
                    destination=imported_stops[-1],
                    verified=verified,
                    source_attribution=attribution.strip()[:200],
                )
                RouteStop.objects.bulk_create([
                    RouteStop(route=route, stop=stop, sequence=index)
                    for index, stop in enumerate(imported_stops, start=1)
                ])
                route_cache[route_key] = route

            service_name = str(entry["service_name"]).strip()
            service_code = str(entry["service_id"]).strip()
            service = RTCService(
                feed=feed,
                service_code=service_code,
                service_name=service_name,
                external_route_id=str(entry["route_id"]).strip(),
                external_trip_id=str(entry["trip_id"]).strip(),
                external_service_id=str(entry.get("schedule_id", "")).strip(),
                route=route,
                stop_times=normalized_stop_times,
                route_geometry=_normalize_geometry(entry.get("geometry", [])),
                service_calendar=_normalize_calendar(entry["calendar"]),
                search_document=" ".join([
                    provider,
                    service_code,
                    service_name,
                    route.name,
                    route.source.name,
                    route.destination.name,
                    *(item["name"] for item in normalized_stop_times),
                ])[:2000],
                is_verified=verified,
            )
            try:
                service.full_clean()
            except ValidationError as error:
                raise ValueError(f"Invalid service record {service.service_code}: {'; '.join(error.messages)}") from error
            services.append(service)

        RTCService.objects.bulk_create(services)
        return feed, len(services)


def parse_gtfs_archive(path):
    path = Path(path)
    if path.stat().st_size > MAX_GTFS_ZIP_SIZE:
        raise ValueError("The GTFS archive exceeds the allowed size.")

    with zipfile.ZipFile(path) as archive:
        members = archive.infolist()
        if any(member.file_size > MAX_GTFS_MEMBER_SIZE for member in members):
            raise ValueError("A GTFS file exceeds the allowed uncompressed size.")
        if sum(member.file_size for member in members) > MAX_GTFS_ZIP_SIZE:
            raise ValueError("The uncompressed GTFS archive exceeds the allowed size.")
        tables = {
            "routes.txt": _read_gtfs_table(archive, "routes.txt", required=True),
            "trips.txt": _read_gtfs_table(archive, "trips.txt", required=True),
            "stops.txt": _read_gtfs_table(archive, "stops.txt", required=True),
            "stop_times.txt": _read_gtfs_table(archive, "stop_times.txt", required=True),
            "shapes.txt": _read_gtfs_table(archive, "shapes.txt"),
            "calendar.txt": _read_gtfs_table(archive, "calendar.txt"),
            "calendar_dates.txt": _read_gtfs_table(archive, "calendar_dates.txt"),
        }

    routes = _unique_rows(tables["routes.txt"], "route_id", "routes.txt")
    trips = _unique_rows(tables["trips.txt"], "trip_id", "trips.txt")
    stops = _unique_rows(tables["stops.txt"], "stop_id", "stops.txt")
    route_times = {}
    for row in tables["stop_times.txt"]:
        trip_id = row.get("trip_id", "").strip()
        if trip_id not in trips:
            raise ValueError("stop_times.txt references a trip that is not present in trips.txt.")
        try:
            sequence = int(row["stop_sequence"])
        except (KeyError, ValueError) as error:
            raise ValueError("GTFS stop_sequence values must be integers.") from error
        if sequence < 0:
            raise ValueError("GTFS stop_sequence values cannot be negative.")
        route_times.setdefault(trip_id, []).append((sequence, row))
    if any(
        len({sequence for sequence, _row in trip_stops}) != len(trip_stops)
        for trip_stops in route_times.values()
    ):
        raise ValueError("A GTFS trip contains duplicate stop_sequence values.")

    calendars = _read_service_calendars(tables["calendar.txt"], tables["calendar_dates.txt"])
    shapes = {}
    for row in tables["shapes.txt"]:
        shape_id = row.get("shape_id", "").strip()
        if not shape_id:
            continue
        try:
            sequence = int(row["shape_pt_sequence"])
            latitude = _coordinate(row.get("shape_pt_lat"), -90, 90)
            longitude = _coordinate(row.get("shape_pt_lon"), -180, 180)
        except (KeyError, ValueError) as error:
            raise ValueError("GTFS shape points must have ordered, valid coordinates.") from error
        if latitude is None or longitude is None:
            raise ValueError("GTFS shape points must include latitude and longitude.")
        shapes.setdefault(shape_id, []).append((sequence, latitude, longitude))
    if any(
        len({sequence for sequence, _latitude, _longitude in points}) != len(points)
        for points in shapes.values()
    ):
        raise ValueError("A GTFS shape contains duplicate shape_pt_sequence values.")

    entries = []
    for trip_id, trip in trips.items():
        route = routes.get(trip.get("route_id", "").strip())
        if route is None:
            raise ValueError(f"Trip {trip_id} references a missing GTFS route.")
        ordered_times = sorted(route_times.get(trip_id, []), key=lambda item: item[0])
        if len(ordered_times) < 2:
            raise ValueError(f"Trip {trip_id} must have at least two stop times.")
        service_id = trip.get("service_id", "").strip()
        if service_id not in calendars:
            raise ValueError(f"Trip {trip_id} has no published calendar or date exceptions.")

        service_stops = []
        for _, stop_time in ordered_times:
            stop_id = stop_time.get("stop_id", "").strip()
            stop = stops.get(stop_id)
            if stop is None:
                raise ValueError(f"Trip {trip_id} references a missing GTFS stop.")
            if stop.get("location_type", "0").strip() not in ("", "0"):
                raise ValueError(f"Trip {trip_id} references a non-boarding GTFS location.")
            service_stops.append({
                "id": stop_id,
                "name": stop.get("stop_name", "").strip(),
                "locality": stop.get("stop_desc", "").strip(),
                "latitude": stop.get("stop_lat", ""),
                "longitude": stop.get("stop_lon", ""),
                "arrival_time": stop_time.get("arrival_time", ""),
                "departure_time": stop_time.get("departure_time", ""),
            })

        shape_id = trip.get("shape_id", "").strip()
        shape = sorted(shapes.get(shape_id, []), key=lambda item: item[0])
        route_name = " ".join(filter(None, (
            route.get("route_short_name", "").strip(),
            route.get("route_long_name", "").strip(),
            trip.get("trip_headsign", "").strip(),
        ))) or route["route_id"]
        service_name = route.get("route_long_name", "").strip() or route.get("route_short_name", "").strip() or route["route_id"]
        entries.append({
            "service_id": route.get("route_short_name", "").strip() or route["route_id"],
            "service_name": service_name,
            "route_id": route["route_id"],
            "trip_id": trip_id,
            "schedule_id": service_id,
            "route_name": route_name,
            "stops": service_stops,
            "geometry": [
                {"latitude": str(latitude), "longitude": str(longitude)}
                for _, latitude, longitude in shape
            ],
            "calendar": calendars[service_id],
        })
    return entries


def parse_tgsrtc_gtfs(path):
    return parse_gtfs_archive(path)


def parse_apsrtc_gtfs(path):
    return parse_gtfs_archive(path)


def parse_apsrtc_feed(path):
    with Path(path).open("r", encoding="utf-8-sig") as source:
        payload = json.load(source)
    if not isinstance(payload, dict) or not isinstance(payload.get("services"), list):
        raise ValueError("APSRTC adapter feed must be a JSON object with a services array.")

    entries = []
    for item in payload["services"]:
        required = ("service_id", "service_name", "route_id", "trip_id", "route_name", "stops", "calendar")
        if not isinstance(item, dict) or any(not item.get(key) for key in required):
            raise ValueError("Each APSRTC service needs IDs, a route name, ordered stops, and a service calendar.")
        if not isinstance(item["stops"], list):
            raise ValueError(f"APSRTC service {item['service_id']} has an invalid stops list.")
        entries.append({
            "service_id": item["service_id"],
            "service_name": item["service_name"],
            "route_id": item["route_id"],
            "trip_id": item["trip_id"],
            "schedule_id": item.get("schedule_id", ""),
            "route_name": item["route_name"],
            "stops": item["stops"],
            "geometry": item.get("geometry", []),
            "calendar": _normalize_calendar(item["calendar"]),
        })
    return entries


def _read_gtfs_table(archive, filename, required=False):
    matching = [
        item for item in archive.namelist()
        if item == filename or item.endswith(f"/{filename}")
    ]
    if not matching:
        if required:
            raise ValueError(f"The GTFS archive is missing {filename}.")
        return []
    member = archive.getinfo(matching[0])
    if member.file_size > MAX_GTFS_MEMBER_SIZE:
        raise ValueError(f"{filename} exceeds the allowed size.")
    with archive.open(member) as source:
        text = io.TextIOWrapper(source, encoding="utf-8-sig", newline="")
        return list(csv.DictReader(text))


def _unique_rows(rows, field, filename):
    result = {}
    for row in rows:
        identifier = row.get(field, "").strip()
        if not identifier or identifier in result:
            raise ValueError(f"{filename} contains a missing or duplicate {field}.")
        result[identifier] = row
    return result


def _read_service_calendars(calendar_rows, exception_rows):
    calendars = {}
    for row in calendar_rows:
        service_id = row.get("service_id", "").strip()
        if not service_id or service_id in calendars:
            raise ValueError("calendar.txt contains a missing or duplicate service_id.")
        service_days = [
            index for index, day in enumerate(GTFS_WEEKDAYS)
            if row.get(day, "").strip() == "1"
        ]
        start = _gtfs_date(row.get("start_date", ""))
        end = _gtfs_date(row.get("end_date", ""))
        if end < start:
            raise ValueError(f"Service {service_id} has an invalid GTFS calendar date range.")
        calendars[service_id] = {
            "start_date": start.isoformat(),
            "end_date": end.isoformat(),
            "service_days": service_days,
            "exceptions": {},
        }

    for row in exception_rows:
        service_id = row.get("service_id", "").strip()
        if not service_id:
            raise ValueError("calendar_dates.txt contains a missing service_id.")
        calendar = calendars.setdefault(service_id, {
            "start_date": None,
            "end_date": None,
            "service_days": [],
            "exceptions": {},
        })
        exception_date = _gtfs_date(row.get("date", ""))
        exception_type = row.get("exception_type", "").strip()
        if exception_type not in ("1", "2"):
            raise ValueError("calendar_dates.txt exception_type must be 1 (added) or 2 (removed).")
        calendar["exceptions"][exception_date.isoformat()] = exception_type == "1"
    return calendars


def _gtfs_date(value):
    parsed = datetime.strptime(value, "%Y%m%d").date()
    return parsed


def _normalize_calendar(calendar):
    if not isinstance(calendar, dict):
        raise ValueError("A service calendar is required.")
    start_value = calendar.get("start_date")
    end_value = calendar.get("end_date")
    if (start_value and not isinstance(start_value, str)) or (end_value and not isinstance(end_value, str)):
        raise ValueError("Calendar dates must use ISO date strings.")
    start = parse_date(start_value) if start_value else None
    end = parse_date(end_value) if end_value else None
    if (start_value and start is None) or (end_value and end is None):
        raise ValueError("Calendar dates must use YYYY-MM-DD format.")
    days = calendar.get("service_days", [])
    exceptions = calendar.get("exceptions", {})
    if not isinstance(days, list) or any(type(day) is not int or day not in range(7) for day in days):
        raise ValueError("service_days must contain weekday numbers from 0 to 6.")
    if not isinstance(exceptions, dict) or any(
        not isinstance(day, str) or parse_date(day) is None or not isinstance(operates, bool)
        for day, operates in exceptions.items()
    ):
        raise ValueError("Calendar exceptions must map ISO dates to boolean service status.")
    if (start and end and end < start) or (not days and not exceptions):
        raise ValueError("The service calendar must define a valid date range, weekdays, or exceptions.")
    return {
        "start_date": start.isoformat() if start else None,
        "end_date": end.isoformat() if end else None,
        "service_days": sorted(set(days)),
        "exceptions": exceptions,
    }


def _normalize_geometry(geometry):
    normalized = []
    for point in geometry:
        if not isinstance(point, dict):
            raise ValueError("Route geometry points must contain latitude and longitude.")
        latitude = _coordinate(point.get("latitude"), -90, 90)
        longitude = _coordinate(point.get("longitude"), -180, 180)
        if latitude is None or longitude is None:
            raise ValueError("Route geometry points must contain latitude and longitude.")
        normalized.append({"latitude": str(latitude), "longitude": str(longitude)})
    return normalized


def _normalize_schedule_time(value):
    if value in (None, ""):
        return ""
    if not isinstance(value, str):
        raise ValueError("Published stop times must use HH:MM:SS strings.")
    parts = value.strip().split(":")
    if len(parts) != 3 or any(not part.isdigit() for part in parts):
        raise ValueError("Published stop times must use HH:MM:SS strings.")
    hours, minutes, seconds = (int(part) for part in parts)
    if hours > 99 or minutes > 59 or seconds > 59:
        raise ValueError("Published stop times contain an invalid hour, minute, or second.")
    return f"{hours:02}:{minutes:02}:{seconds:02}"


def _coordinate(value, minimum, maximum):
    if value in (None, ""):
        return None
    try:
        coordinate = Decimal(str(value))
    except (InvalidOperation, ValueError) as error:
        raise ValueError("Coordinates must be decimal numbers.") from error
    if not coordinate.is_finite() or coordinate < minimum or coordinate > maximum:
        raise ValueError("A coordinate is outside its valid range.")
    try:
        return coordinate.quantize(Decimal("0.000001"))
    except InvalidOperation as error:
        raise ValueError("Coordinates must have a supported decimal precision.") from error
