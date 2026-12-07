from datetime import timedelta

from django.utils import timezone
from rest_framework.test import APITestCase

from apps.accounts.models import User
from apps.bookings.models import Booking
from apps.geography.models import Route, Stop
from apps.journeys.models import Journey
from .models import Bus


class OperatorFleetIsolationTests(APITestCase):
    def setUp(self):
        self.first = User.objects.create_user(
            username="operator_one", email="one@example.com", password="SafePass!234", role=User.Role.OPERATOR,
        )
        self.second = User.objects.create_user(
            username="operator_two", email="two@example.com", password="SafePass!234", role=User.Role.OPERATOR,
        )
        self.customer = User.objects.create_user(username="rider", email="rider@example.com", password="SafePass!234")
        Bus.objects.create(operator=self.first, registration_number="TS09AA1000", capacity=1, seat_numbers=["A1"])
        self.url = "/api/v1/operator/buses/"

    def test_operator_can_only_list_own_buses(self):
        self.client.force_authenticate(self.second)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["results"], [])

    def test_customer_cannot_read_operator_inventory(self):
        self.client.force_authenticate(self.customer)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 403)

    def test_operator_cannot_edit_another_operator_bus(self):
        own_url = "/api/v1/operator/buses/"
        self.client.force_authenticate(self.first)
        bus = Bus.objects.get(registration_number="TS09AA1000")
        response = self.client.patch(f"{own_url}{bus.id}/", {"bus_name": "Updated"})
        self.assertEqual(response.status_code, 200)
        self.client.force_authenticate(self.second)
        response = self.client.patch(f"{own_url}{bus.id}/", {"bus_name": "Unauthorized"})
        self.assertEqual(response.status_code, 404)

    def test_operator_can_update_capacity_and_seat_inventory(self):
        self.client.force_authenticate(self.first)
        bus = Bus.objects.get(registration_number="TS09AA1000")
        response = self.client.patch(self.url + f"{bus.id}/", {
            "capacity": 2,
            "seat_numbers": ["A1", "A2"],
        }, format="json")
        self.assertEqual(response.status_code, 200, response.data)
        bus.refresh_from_db()
        self.assertEqual(bus.capacity, 2)
        self.assertEqual(bus.seat_numbers, ["A1", "A2"])

    def test_operator_cannot_remove_a_seat_with_an_active_booking(self):
        bus = Bus.objects.get(registration_number="TS09AA1000")
        source = Stop.objects.create(name="Start", verified=True)
        destination = Stop.objects.create(name="End", verified=True)
        route = Route.objects.create(name="Fleet test route", source=source, destination=destination, verified=True)
        journey = Journey.objects.create(
            bus=bus, route=route, departure_time=timezone.now() + timedelta(days=1),
        )
        Booking.objects.create(
            customer=self.customer,
            journey=journey,
            seat_number="A1",
            hold_expires_at=timezone.now() + timedelta(minutes=5),
        )
        self.client.force_authenticate(self.first)
        response = self.client.patch(self.url + f"{bus.id}/", {
            "capacity": 1,
            "seat_numbers": ["A2"],
        }, format="json")
        self.assertEqual(response.status_code, 400)
        bus.refresh_from_db()
        self.assertEqual(bus.seat_numbers, ["A1"])

    def test_operator_can_delete_a_bus_without_journeys(self):
        self.client.force_authenticate(self.first)
        bus = Bus.objects.get(registration_number="TS09AA1000")
        bus_id = bus.id
        response = self.client.delete(self.url + f"{bus_id}/")
        self.assertEqual(response.status_code, 204)
        self.assertFalse(Bus.objects.filter(pk=bus_id).exists())

    def test_operator_cannot_delete_a_bus_with_journey_history(self):
        bus = Bus.objects.get(registration_number="TS09AA1000")
        source = Stop.objects.create(name="Start", verified=True)
        destination = Stop.objects.create(name="End", verified=True)
        route = Route.objects.create(name="Bus delete test route", source=source, destination=destination, verified=True)
        Journey.objects.create(
            bus=bus, route=route, departure_time=timezone.now() + timedelta(days=1),
        )
        self.client.force_authenticate(self.first)
        response = self.client.delete(self.url + f"{bus.id}/")
        self.assertEqual(response.status_code, 403)
        self.assertTrue(Bus.objects.filter(pk=bus.id).exists())
