import math
import uuid
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import User
from apps.journeys.models import Journey
from apps.protection.services import process_demo_gps_update
from .models import (
    DemoAlertEvent,
    DemoCallSimulation,
    DemoGPSUpdate,
    DemoScenario,
    DemoSessionEvent,
)


def geometry_points(journey):
    geometry = journey.route.route_geometry or {}
    coordinates = geometry.get("coordinates", []) if isinstance(geometry, dict) else []
    points = []
    for coordinate in coordinates:
        if not isinstance(coordinate, (list, tuple)) or len(coordinate) < 2:
            continue
        longitude, latitude = coordinate[:2]
        try:
            longitude, latitude = float(longitude), float(latitude)
        except (TypeError, ValueError):
            continue
        if math.isfinite(latitude) and math.isfinite(longitude) and -90 <= latitude <= 90 and -180 <= longitude <= 180:
            points.append((longitude, latitude))
    return points


def _distance_squared(point_a, point_b):
    latitude_delta = point_a[1] - point_b[1]
    longitude_delta = (point_a[0] - point_b[0]) * math.cos(math.radians(point_a[1]))
    return latitude_delta * latitude_delta + longitude_delta * longitude_delta


def _distance_meters(point_a, point_b):
    earth_radius_m = 6_371_000
    latitude_a, latitude_b = math.radians(point_a[1]), math.radians(point_b[1])
    delta_latitude = latitude_b - latitude_a
    delta_longitude = math.radians(point_b[0] - point_a[0])
    haversine = (
        math.sin(delta_latitude / 2) ** 2
        + math.cos(latitude_a) * math.cos(latitude_b)
        * math.sin(delta_longitude / 2) ** 2
    )
    return 2 * earth_radius_m * math.asin(math.sqrt(haversine))


def _geometry_index_at_distance_fraction(points, start_index, end_index, fraction):
    if start_index == end_index:
        return float(start_index)
    step = 1 if end_index > start_index else -1
    segments = [
        (index, index + step, _distance_meters(points[index], points[index + step]))
        for index in range(start_index, end_index, step)
    ]
    total_distance = sum(distance for _, _, distance in segments)
    if total_distance <= 0:
        return start_index + (end_index - start_index) * fraction

    remaining_distance = total_distance * max(0.0, min(float(fraction), 1.0))
    for current_index, next_index, segment_distance in segments:
        if segment_distance == 0:
            continue
        if remaining_distance <= segment_distance:
            segment_fraction = remaining_distance / segment_distance
            return current_index + (next_index - current_index) * segment_fraction
        remaining_distance -= segment_distance
    return float(end_index)


def _distance_at_geometry_index(points, geometry_index):
    geometry_index = max(0.0, min(float(geometry_index), len(points) - 1))
    lower_index = int(geometry_index)
    distance = sum(
        _distance_meters(points[index], points[index + 1])
        for index in range(lower_index)
    )
    fraction = geometry_index - lower_index
    if fraction and lower_index + 1 < len(points):
        distance += _distance_meters(points[lower_index], points[lower_index + 1]) * fraction
    return distance


def route_progress_percent(journey, geometry_index):
    try:
        points, stop_indices = stop_geometry_indices(journey)
    except ValidationError:
        return None
    start_distance = _distance_at_geometry_index(points, stop_indices[0])
    end_distance = _distance_at_geometry_index(points, stop_indices[-1])
    route_distance = end_distance - start_distance
    if route_distance <= 0:
        return None
    current_distance = _distance_at_geometry_index(points, geometry_index)
    progress = ((current_distance - start_distance) / route_distance) * 100
    return round(max(0, min(progress, 100)), 1)


def record_session_event(
    scenario, event_type, description, *, status=DemoSessionEvent.Status.SUCCESS,
    demo_booking=None, metadata=None, idempotency_key=None,
):
    event_data = {
        "scenario": scenario,
        "demo_booking": demo_booking,
        "event_type": event_type,
        "description": description,
        "status": status,
        "metadata": metadata or {},
    }
    if idempotency_key:
        return DemoSessionEvent.objects.get_or_create(
            idempotency_key=idempotency_key,
            defaults=event_data,
        )[0]
    return DemoSessionEvent.objects.create(**event_data)


def cancel_pending_communications(scenario, completed_at):
    pending_alerts = DemoAlertEvent.objects.select_for_update().filter(
        demo_booking__scenario=scenario,
        status__in=(DemoAlertEvent.Status.CREATED, DemoAlertEvent.Status.QUEUED),
    )
    for alert in pending_alerts:
        alert.status = DemoAlertEvent.Status.CANCELLED
        alert.save(update_fields=("status",))
        if alert.channel == DemoAlertEvent.Channel.SMS:
            record_session_event(
                scenario,
                DemoSessionEvent.Type.SMS_CANCELLED,
                "Pending simulated SMS cancelled.",
                status=DemoSessionEvent.Status.CANCELLED,
                demo_booking=alert.demo_booking,
                metadata={"alert_event_id": alert.pk},
                idempotency_key=f"cancel:sms:{alert.pk}",
            )

    pending_calls = DemoCallSimulation.objects.select_for_update().filter(
        alert_event__demo_booking__scenario=scenario,
        status__in=(DemoCallSimulation.Status.INITIATED, DemoCallSimulation.Status.RINGING),
    )
    for call in pending_calls:
        call.status = DemoCallSimulation.Status.CANCELLED
        call.completed_at = completed_at
        call.save(update_fields=("status", "completed_at", "updated_at"))
        record_session_event(
            scenario,
            DemoSessionEvent.Type.CALL_CANCELLED,
            "Pending simulated call cancelled.",
            status=DemoSessionEvent.Status.CANCELLED,
            demo_booking=call.alert_event.demo_booking,
            metadata={"call_id": call.pk},
            idempotency_key=f"cancel:call:{call.pk}",
        )


def stop_geometry_indices(journey):
    points = geometry_points(journey)
    if len(points) < 2:
        raise ValidationError("This journey has no usable verified route geometry for demo movement.")

    route_stops = list(
        journey.route.route_stops.select_related("stop").order_by("sequence")
    )
    if (
        len(route_stops) < 2
        or route_stops[0].stop_id != journey.route.source_id
        or route_stops[-1].stop_id != journey.route.destination_id
        or not journey.route.source.verified
        or not journey.route.destination.verified
        or journey.route.source.latitude is None
        or journey.route.source.longitude is None
        or journey.route.destination.latitude is None
        or journey.route.destination.longitude is None
        or any(
        not item.stop.verified or item.stop.latitude is None or item.stop.longitude is None
        for item in route_stops
        )
    ):
        raise ValidationError("Every demo route stop must be verified and have coordinates.")

    indices = []
    for item in route_stops:
        stop_point = (float(item.stop.longitude), float(item.stop.latitude))
        closest_index = min(
            range(len(points)),
            key=lambda index: _distance_squared(points[index], stop_point),
        )
        if _distance_squared(points[closest_index], stop_point) > 0.0001:
            raise ValidationError("The route geometry does not sufficiently match its verified stops.")
        if indices and closest_index < indices[-1]:
            raise ValidationError("The route geometry does not follow the verified stop order.")
        indices.append(closest_index)
    return points, indices


def validate_demo_selection(bus, journey):
    if (
        bus is None
        or journey is None
        or journey.bus_id != bus.id
        or not bus.active
        or not bus.verified
        or not bus.demo_eligible
        or not bus.operator.is_active
        or bus.operator.role != User.Role.OPERATOR
        or not journey.demo_eligible
        or journey.rtc_service_id is not None
        or journey.created_by_id not in (None, bus.operator_id)
        or journey.status not in (Journey.Status.SCHEDULED, Journey.Status.RUNNING)
        or (
            journey.status == Journey.Status.SCHEDULED
            and journey.departure_time <= timezone.now()
        )
        or not journey.route.verified
        or not journey.route.source.verified
        or not journey.route.destination.verified
    ):
        raise ValidationError("Select an active, verified, demo-eligible upcoming private-bus journey.")
    return stop_geometry_indices(journey)


def _point_at_index(points, point_index):
    lower_index = max(0, min(int(point_index), len(points) - 1))
    upper_index = min(lower_index + 1, len(points) - 1)
    fraction = float(point_index) - lower_index
    lower_point, upper_point = points[lower_index], points[upper_index]
    return (
        lower_point[0] + (upper_point[0] - lower_point[0]) * fraction,
        lower_point[1] + (upper_point[1] - lower_point[1]) * fraction,
    )


def _save_location(scenario, points, point_index):
    longitude, latitude = _point_at_index(points, point_index)
    now = timezone.now()
    scenario.geometry_index = Decimal(f"{point_index:.6f}")
    scenario.current_longitude = Decimal(f"{longitude:.6f}")
    scenario.current_latitude = Decimal(f"{latitude:.6f}")
    scenario.last_gps_at = now
    scenario.save(update_fields=(
        "current_stop_index", "geometry_index", "current_longitude",
        "current_latitude", "last_gps_at", "movement_ticks", "updated_at",
    ))
    update = DemoGPSUpdate.objects.create(
        scenario=scenario,
        event_id=uuid.uuid4(),
        longitude=scenario.current_longitude,
        latitude=scenario.current_latitude,
        recorded_at=now,
    )
    record_session_event(
        scenario,
        DemoSessionEvent.Type.GPS_UPDATED,
        "Simulated GPS position recorded.",
        status=DemoSessionEvent.Status.SIMULATED,
        metadata={
            "latitude": str(scenario.current_latitude),
            "longitude": str(scenario.current_longitude),
            "gps_event_id": str(update.event_id),
        },
        idempotency_key=f"gps:{update.event_id}",
    )
    process_demo_gps_update(update)
    return update


@transaction.atomic
def start_scenario(scenario):
    scenario = DemoScenario.objects.select_for_update().select_related(
        "journey__route",
    ).get(pk=scenario.pk)
    if scenario.status != DemoScenario.Status.READY:
        raise ValidationError("Only a ready demo scenario can be started.")
    points, stop_indices = validate_demo_selection(scenario.bus, scenario.journey)
    scenario.status = DemoScenario.Status.RUNNING
    scenario.current_stop_index = 0
    scenario.target_stop_index = 0
    scenario.started_at = timezone.now()
    scenario.completed_at = None
    scenario.geometry_index = stop_indices[0]
    scenario.movement_ticks = 0
    scenario.save(update_fields=(
        "status", "current_stop_index", "target_stop_index", "started_at",
        "completed_at", "geometry_index", "movement_ticks", "updated_at",
    ))
    record_session_event(
        scenario,
        DemoSessionEvent.Type.BUS_STARTED,
        "Demo bus simulation started.",
        status=DemoSessionEvent.Status.SIMULATED,
        idempotency_key=f"scenario:{scenario.pk}:started",
    )
    _save_location(scenario, points, stop_indices[0])
    return scenario


@transaction.atomic
def control_scenario(scenario, action):
    scenario = DemoScenario.objects.select_for_update().select_related(
        "journey__route",
    ).get(pk=scenario.pk)
    if action == "start":
        return start_scenario(scenario)
    if action == "pause":
        if scenario.status != DemoScenario.Status.RUNNING:
            raise ValidationError("Only a running demo can be paused.")
        scenario.status = DemoScenario.Status.PAUSED
        scenario.save(update_fields=("status", "updated_at"))
        record_session_event(
            scenario, DemoSessionEvent.Type.BUS_PAUSED, "Demo bus simulation paused.",
            status=DemoSessionEvent.Status.SIMULATED,
        )
    elif action == "resume":
        if scenario.status != DemoScenario.Status.PAUSED:
            raise ValidationError("Only a paused demo can be resumed.")
        scenario.status = DemoScenario.Status.RUNNING
        scenario.save(update_fields=("status", "updated_at"))
        record_session_event(
            scenario, DemoSessionEvent.Type.BUS_RESUMED, "Demo bus simulation resumed.",
            status=DemoSessionEvent.Status.SIMULATED,
        )
    elif action in ("next_stop", "previous_stop"):
        if scenario.status not in (DemoScenario.Status.RUNNING, DemoScenario.Status.PAUSED):
            raise ValidationError("Start the demo before selecting a stop.")
        if scenario.current_stop_index != scenario.target_stop_index:
            raise ValidationError("Let the current simulated movement reach its selected stop first.")
        _, stop_indices = stop_geometry_indices(scenario.journey)
        if action == "next_stop":
            target_index = min(scenario.current_stop_index + 1, len(stop_indices) - 1)
        else:
            target_index = max(scenario.current_stop_index - 1, 0)
        scenario.target_stop_index = target_index
        scenario.movement_ticks = 0
        scenario.save(update_fields=("target_stop_index", "movement_ticks", "updated_at"))
        stops = list(scenario.journey.route.route_stops.select_related("stop").order_by("sequence"))
        target_stop = stops[target_index].stop
        record_session_event(
            scenario,
            DemoSessionEvent.Type.STOP_SELECTED,
            f"Demo route movement selected {target_stop.name}.",
            status=DemoSessionEvent.Status.SIMULATED,
            metadata={"stop_id": target_stop.pk, "stop_index": target_index},
        )
    elif action == "advance":
        if scenario.status != DemoScenario.Status.RUNNING:
            raise ValidationError("Only a running demo can advance.")
        try:
            points, stop_indices = stop_geometry_indices(scenario.journey)
        except ValidationError as error:
            scenario.status = DemoScenario.Status.FAILED
            scenario.completed_at = timezone.now()
            scenario.save(update_fields=("status", "completed_at", "updated_at"))
            record_session_event(
                scenario,
                DemoSessionEvent.Type.DEMO_FAILED,
                "Demo movement stopped because the route geometry is invalid.",
                status=DemoSessionEvent.Status.FAILED,
                metadata={"error": error.messages},
            )
            cancel_pending_communications(scenario, scenario.completed_at)
            return scenario
        start_geometry_index = stop_indices[scenario.current_stop_index]
        target_geometry_index = stop_indices[scenario.target_stop_index]
        if target_geometry_index == start_geometry_index:
            scenario.current_stop_index = scenario.target_stop_index
            scenario.save(update_fields=("current_stop_index", "updated_at"))
            return scenario
        scenario.movement_ticks = min(scenario.movement_ticks + 1, 10)
        fraction = scenario.movement_ticks / 10
        next_geometry_index = _geometry_index_at_distance_fraction(
            points, start_geometry_index, target_geometry_index, fraction,
        )
        if scenario.movement_ticks == 10:
            scenario.current_stop_index = scenario.target_stop_index
        update = _save_location(scenario, points, next_geometry_index)
        if scenario.movement_ticks == 10:
            stops = list(scenario.journey.route.route_stops.select_related("stop").order_by("sequence"))
            reached_stop = stops[scenario.current_stop_index].stop
            record_session_event(
                scenario,
                DemoSessionEvent.Type.STOP_REACHED,
                f"Demo bus reached {reached_stop.name}.",
                status=DemoSessionEvent.Status.SIMULATED,
                metadata={"stop_id": reached_stop.pk, "stop_index": scenario.current_stop_index},
                idempotency_key=f"stop:{update.event_id}",
            )
            scenario.movement_ticks = 0
            scenario.save(update_fields=("movement_ticks", "updated_at"))
        scenario.refresh_from_db(fields=(
            "current_stop_index", "geometry_index", "current_latitude",
            "current_longitude", "last_gps_at", "movement_ticks",
        ))
    elif action in ("end", "cancel"):
        if scenario.status in (
            DemoScenario.Status.COMPLETED, DemoScenario.Status.CANCELLED,
            DemoScenario.Status.FAILED,
        ):
            return scenario
        cancelled = action == "cancel"
        scenario.status = (
            DemoScenario.Status.CANCELLED if cancelled else DemoScenario.Status.COMPLETED
        )
        scenario.completed_at = timezone.now()
        scenario.save(update_fields=("status", "completed_at", "updated_at"))
        cancel_pending_communications(scenario, scenario.completed_at)
        event_type = (
            DemoSessionEvent.Type.DEMO_CANCELLED if cancelled
            else DemoSessionEvent.Type.DEMO_ENDED
        )
        record_session_event(
            scenario,
            event_type,
            "Demo session cancelled." if cancelled else "Demo session completed.",
            status=DemoSessionEvent.Status.CANCELLED if cancelled else DemoSessionEvent.Status.SUCCESS,
        )
    else:
        raise ValidationError({
            "action": "Choose start, next_stop, previous_stop, pause, resume, advance, end, or cancel."
        })
    return scenario
