"""Validate geography data integrity (`python manage.py validate_geography`)."""

from django.core.management.base import BaseCommand, CommandError

from apps.geography.models import ApprovalStatus, BusStop, Route


class Command(BaseCommand):
    help = "Validate verified geography stops, coordinates, and ordered route stops."

    def handle(self, *args, **options):
        errors = []
        active_stops = BusStop.objects.filter(approval_status=ApprovalStatus.APPROVED, is_active=True)
        for stop in active_stops:
            lat, lng = float(stop.latitude), float(stop.longitude)
            if not (-90.0 <= lat <= 90.0) or not (-180.0 <= lng <= 180.0) or (lat == 0.0 and lng == 0.0):
                errors.append(f"Invalid coordinates on BusStop {stop.code}: ({lat}, {lng})")

        active_routes = Route.objects.filter(approval_status=ApprovalStatus.APPROVED, is_active=True)
        for route in active_routes:
            r_stops = list(
                route.stops.filter(
                    bus_stop__approval_status=ApprovalStatus.APPROVED,
                    bus_stop__is_active=True,
                )
                .select_related("bus_stop")
                .order_by("stop_order")
            )
            if len(r_stops) < 2:
                errors.append(f"Route {route.code} has fewer than 2 stops.")
            orders = [s.stop_order for s in r_stops]
            if orders != list(range(1, len(r_stops) + 1)):
                errors.append(f"Route {route.code} has non-sequential stop_order values: {orders}")
            if r_stops and (
                r_stops[0].bus_stop_id != route.origin_stop_id
                or r_stops[-1].bus_stop_id != route.destination_stop_id
            ):
                errors.append(f"Route {route.code} origin/destination do not match its first/last ordered stops.")

            distances = [float(stop.distance_from_origin_km) for stop in r_stops]
            if distances != sorted(distances):
                errors.append(f"Route {route.code} distances are not ordered by stop sequence.")

            if route.geometry_status == Route.GeometryStatus.VERIFIED:
                if len(route.geometry) < 2:
                    errors.append(f"Route {route.code} is marked geometry VERIFIED but has fewer than 2 points.")
                if not route.route_data_source_id or not route.route_data_source.is_verified or not route.source_url:
                    errors.append(
                        f"Route {route.code} geometry is VERIFIED without a verified route source and source URL."
                    )
                for point in route.geometry:
                    if (
                        not isinstance(point, list)
                        or len(point) != 2
                        or not all(isinstance(value, (int, float)) for value in point)
                        or not (-90.0 <= point[0] <= 90.0)
                        or not (-180.0 <= point[1] <= 180.0)
                        or (point[0] == 0.0 and point[1] == 0.0)
                    ):
                        errors.append(f"Route {route.code} has invalid verified geometry point: {point!r}")

        if errors:
            raise CommandError("Geography validation failed:\n" + "\n".join(errors))

        self.stdout.write(
            self.style.SUCCESS(
                f"Geography validation passed: {active_stops.count()} approved active stops, "
                f"{active_routes.count()} approved active routes."
            )
        )
        self.stdout.write(
            f"Route geometry: {active_routes.filter(geometry_status=Route.GeometryStatus.VERIFIED).count()} verified, "
            f"{active_routes.exclude(geometry_status=Route.GeometryStatus.VERIFIED).count()} pending/unverified."
        )
