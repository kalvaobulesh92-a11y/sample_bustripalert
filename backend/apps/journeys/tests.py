from datetime import timedelta

from django.utils import timezone
from rest_framework.test import APITestCase

from apps.accounts.models import User
from apps.bookings.models import Booking
from apps.fleet.models import Bus
from apps.geography.models import Route, RouteStop, Stop
from .models import Journey
from apps.tracking.models import GPSUpdate


class JourneySearchTests(APITestCase):
    def setUp(self):
        self.operator = User.objects.create_user(
            username="operator", email="operator@example.com", password="SafePass!234", role=User.Role.OPERATOR,
        )
        self.operator.first_name = "Skyline"
        self.operator.last_name = "Transit"
        self.operator.save(update_fields=("first_name", "last_name"))
        self.source = Stop.objects.create(name="Hyderabad", verified=True)
        self.destination = Stop.objects.create(name="Warangal", verified=True)
        self.route = Route.objects.create(
            name="Hyderabad to Warangal", source=self.source, destination=self.destination, verified=True,
        )
        self.bus = Bus.objects.create(
            operator=self.operator, registration_number="TS 09 AB 1234", bus_name="City Rider",
            fleet_name="Metro Fleet", capacity=2, seat_numbers=["A1", "A2"], verified=True,
        )
        self.journey = Journey.objects.create(
            bus=self.bus, route=self.route, departure_time=timezone.now() + timedelta(days=1),
        )

    def test_search_is_case_insensitive_and_ignores_registration_formatting(self):
        response = self.client.get("/api/v1/journeys/?query=ts-09-ab-1234")
        self.assertEqual(response.status_code, 200)
        self.assertEqual([item["id"] for item in response.data["results"]], [self.journey.id])
        result = response.data["results"][0]
        self.assertEqual(result["registration_number"], "TS 09 AB 1234")
        self.assertEqual(result["operator_name"], "Skyline Transit")

    def test_search_matches_bus_fleet_and_operator_names(self):
        for query in ("city rider", "metro fleet", "skyline", "transit"):
            with self.subTest(query=query):
                response = self.client.get("/api/v1/journeys/", {"query": query})
                self.assertEqual(response.status_code, 200)
                self.assertEqual([item["id"] for item in response.data["results"]], [self.journey.id])

    def test_source_destination_and_date_filters_combine(self):
        local_departure = timezone.localtime(self.journey.departure_time)
        response = self.client.get("/api/v1/journeys/", {
            "source": "hyderabad",
            "destination": "warangal",
            "date": local_departure.date().isoformat(),
        })
        self.assertEqual(response.status_code, 200)
        self.assertEqual([item["id"] for item in response.data["results"]], [self.journey.id])

    def test_customer_source_and_destination_search_ignore_case_and_spacing(self):
        response = self.client.get("/api/v1/journeys/", {
            "source": "h y d e r a b a d",
            "destination": "WARANGAL",
        })
        self.assertEqual(response.status_code, 200)
        self.assertEqual([item["id"] for item in response.data["results"]], [self.journey.id])

    def test_customer_route_search_matches_published_route_code(self):
        self.route.route_code = "HYD-101"
        self.route.save(update_fields=("route_code",))
        response = self.client.get("/api/v1/journeys/", {"query": "hyd 101"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual([item["id"] for item in response.data["results"]], [self.journey.id])

    def test_no_gps_update_is_not_displayed_as_live(self):
        response = self.client.get("/api/v1/journeys/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["results"][0]["gps_status"], "GPS_UNAVAILABLE")

    def test_stale_manual_coordinate_update_is_labeled_operator_reported(self):
        GPSUpdate.objects.create(
            journey=self.journey,
            latitude="17.385000",
            longitude="78.486700",
            recorded_at=timezone.now() - timedelta(minutes=10),
        )
        response = self.client.get("/api/v1/journeys/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["results"][0]["gps_status"], "OPERATOR_REPORTED_STALE")

    def test_search_result_includes_ordered_stops_seat_inventory_and_latest_gps(self):
        middle = Stop.objects.create(name="Intermediate", verified=True)
        RouteStop.objects.bulk_create([
            RouteStop(route=self.route, stop=self.source, sequence=1),
            RouteStop(route=self.route, stop=middle, sequence=2),
            RouteStop(route=self.route, stop=self.destination, sequence=3),
        ])
        Booking.objects.create(
            customer=User.objects.create_user(username="rider", email="rider@example.com", password="SafePass!234"),
            journey=self.journey,
            seat_number="A1",
            status=Booking.Status.CONFIRMED,
            payment_status=Booking.PaymentStatus.SIMULATED,
            hold_expires_at=None,
        )
        older = timezone.now() - timedelta(minutes=1)
        newest = timezone.now()
        GPSUpdate.objects.create(
            journey=self.journey, latitude="17.385000", longitude="78.486700", recorded_at=older,
        )
        GPSUpdate.objects.create(
            journey=self.journey, latitude="17.386000", longitude="78.487700", recorded_at=newest,
        )

        response = self.client.get("/api/v1/journeys/")
        result = response.data["results"][0]
        self.assertEqual(result["stop_count"], 3)
        self.assertEqual(
            [stop["stop"]["name"] for stop in result["route_details"]["ordered_stops"]],
            ["Hyderabad", "Intermediate", "Warangal"],
        )
        self.assertEqual(result["seat_capacity"], 2)
        self.assertEqual(result["available_seats"], ["A2"])
        self.assertEqual(result["gps_status"], "OPERATOR_REPORTED_FRESH")
        self.assertEqual(result["last_gps_update"], newest)

    def test_unverified_routes_are_not_passenger_search_results(self):
        self.route.verified = False
        self.route.save(update_fields=("verified",))
        response = self.client.get("/api/v1/journeys/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["results"], [])

    def test_invalid_date_filter_returns_validation_error(self):
        response = self.client.get("/api/v1/journeys/?date=not-a-date")
        self.assertEqual(response.status_code, 400)

    def test_search_punctuation_does_not_match_every_journey(self):
        response = self.client.get("/api/v1/journeys/?query=-")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["results"], [])

    def test_operator_cannot_create_a_journey_using_another_operators_bus(self):
        other_operator = User.objects.create_user(
            username="other_operator", email="other@example.com", password="SafePass!234",
            role=User.Role.OPERATOR,
        )
        other_bus = Bus.objects.create(
            operator=other_operator, registration_number="TS09ZZ9999", capacity=1,
            seat_numbers=["A1"], verified=True,
        )
        self.client.force_authenticate(self.operator)
        response = self.client.post("/api/v1/operator/journeys/", {
            "bus": other_bus.id,
            "route": self.route.id,
            "departure_time": (timezone.now() + timedelta(days=2)).isoformat(),
        })
        self.assertEqual(response.status_code, 400)
        self.assertEqual(Journey.objects.filter(bus=other_bus).count(), 0)

    def test_operator_can_create_private_journey_with_its_own_seat_capacity_and_layout(self):
        self.client.force_authenticate(self.operator)
        response = self.client.post("/api/v1/operator/journeys/", {
            "bus": self.bus.id,
            "route": self.route.id,
            "departure_time": (timezone.now() + timedelta(days=2)).isoformat(),
            "seat_capacity": 1,
            "seat_numbers": ["BTA-1"],
        }, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        journey = Journey.objects.get(pk=response.data["id"])
        self.assertEqual(journey.seat_capacity, 1)
        self.assertEqual(journey.available_seat_numbers, ["BTA-1"])
        self.assertEqual(journey.available_seat_capacity, 1)

    def test_operator_journey_list_is_scoped_to_the_authenticated_operator(self):
        other_operator = User.objects.create_user(
            username="other_operator", email="other@example.com", password="SafePass!234",
            role=User.Role.OPERATOR,
        )
        other_bus = Bus.objects.create(
            operator=other_operator, registration_number="TS09ZZ9999", capacity=1,
            seat_numbers=["A1"], verified=True,
        )
        other_journey = Journey.objects.create(
            bus=other_bus, route=self.route, departure_time=timezone.now() + timedelta(days=2),
        )
        self.client.force_authenticate(self.operator)
        first_response = self.client.get("/api/v1/operator/journeys/")
        self.assertEqual(first_response.status_code, 200)
        self.assertEqual([item["id"] for item in first_response.data["results"]], [self.journey.id])

        self.client.force_authenticate(other_operator)
        second_response = self.client.get("/api/v1/operator/journeys/")
        self.assertEqual(second_response.status_code, 200)
        self.assertEqual([item["id"] for item in second_response.data["results"]], [other_journey.id])

    def test_operator_can_update_and_delete_an_unused_future_journey(self):
        self.client.force_authenticate(self.operator)
        url = f"/api/v1/operator/journeys/{self.journey.id}/"
        new_departure = timezone.now() + timedelta(days=3)
        updated = self.client.patch(url, {"departure_time": new_departure.isoformat()})
        self.assertEqual(updated.status_code, 200, updated.data)
        self.journey.refresh_from_db()
        self.assertEqual(self.journey.departure_time, new_departure)

        deleted = self.client.delete(url)
        self.assertEqual(deleted.status_code, 204)
        self.assertFalse(Journey.objects.filter(pk=self.journey.pk).exists())

    def test_operator_cannot_access_another_operators_journey_detail(self):
        other_operator = User.objects.create_user(
            username="other_operator", email="other@example.com", password="SafePass!234",
            role=User.Role.OPERATOR,
        )
        other_bus = Bus.objects.create(
            operator=other_operator, registration_number="TS09ZZ9999", capacity=1, seat_numbers=["A1"],
        )
        other_journey = Journey.objects.create(
            bus=other_bus, route=self.route, departure_time=timezone.now() + timedelta(days=2),
        )
        self.client.force_authenticate(self.operator)
        url = f"/api/v1/operator/journeys/{other_journey.id}/"
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.patch(url, {"arrival_time": (timezone.now() + timedelta(days=2, hours=1)).isoformat()}).status_code, 404)
        self.assertEqual(self.client.delete(url).status_code, 404)

    def test_journey_with_booking_cannot_be_deleted_or_have_its_route_changed(self):
        customer = User.objects.create_user(username="rider", email="rider@example.com", password="SafePass!234")
        Booking.objects.create(customer=customer, journey=self.journey, seat_number="A1")
        other_route = Route.objects.create(
            name="Alternate route", source=self.source, destination=self.destination, verified=True,
        )
        self.client.force_authenticate(self.operator)
        url = f"/api/v1/operator/journeys/{self.journey.id}/"
        deleted = self.client.delete(url)
        changed = self.client.patch(url, {"route": other_route.id})
        self.assertEqual(deleted.status_code, 400)
        self.assertEqual(changed.status_code, 400)
        self.assertTrue(Journey.objects.filter(pk=self.journey.id).exists())

    def test_non_operator_cannot_access_journey_management_detail(self):
        self.client.force_authenticate(User.objects.create_user(
            username="rider", email="rider@example.com", password="SafePass!234",
        ))
        response = self.client.get(f"/api/v1/operator/journeys/{self.journey.id}/")
        self.assertEqual(response.status_code, 403)
