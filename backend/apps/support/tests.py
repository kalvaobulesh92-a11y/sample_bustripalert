from rest_framework.test import APITestCase

from apps.accounts.models import User
from apps.support.models import SupportTicket
from apps.fleet.models import Bus
from apps.geography.models import Route, Stop
from apps.journeys.models import Journey
from apps.bookings.models import Booking
from django.utils import timezone
from datetime import timedelta


class SupportTicketTests(APITestCase):
    def setUp(self):
        self.customer = User.objects.create_user(username="rider", email="rider@example.com", password="SafePass!234")
        self.other = User.objects.create_user(username="other", email="other@example.com", password="SafePass!234")

    def test_customer_can_create_and_read_own_support_ticket(self):
        self.client.force_authenticate(self.customer)
        response = self.client.post("/api/v1/support/tickets/", {
            "category": "missed_bus",
            "subject": "Need missed-bus assistance",
            "description": "Please provide available alternatives.",
        })
        self.assertEqual(response.status_code, 201)
        history = self.client.get("/api/v1/support/tickets/")
        self.assertEqual(history.status_code, 200)
        self.assertEqual(history.data["results"][0]["subject"], "Need missed-bus assistance")

    def test_operator_cannot_use_customer_support_endpoint(self):
        operator = User.objects.create_user(
            username="operator", email="operator@example.com", password="SafePass!234",
            role=User.Role.OPERATOR,
        )
        self.client.force_authenticate(operator)
        self.assertEqual(self.client.get("/api/v1/support/tickets/").status_code, 403)

    def test_customer_cannot_attach_another_customer_booking(self):
        operator = User.objects.create_user(
            username="operator", email="operator@example.com", password="SafePass!234", role=User.Role.OPERATOR,
        )
        source = Stop.objects.create(name="Start", verified=True)
        destination = Stop.objects.create(name="End", verified=True)
        route = Route.objects.create(name="Route", source=source, destination=destination, verified=True)
        bus = Bus.objects.create(
            operator=operator, registration_number="TS09SUP001", capacity=1,
            seat_numbers=["A1"], verified=True,
        )
        journey = Journey.objects.create(
            bus=bus, route=route, departure_time=timezone.now() + timedelta(days=1),
        )
        booking = Booking.objects.create(customer=self.other, journey=journey, seat_number="A1")
        self.client.force_authenticate(self.customer)
        response = self.client.post("/api/v1/support/tickets/", {
            "booking": booking.id,
            "category": "booking",
            "subject": "My booking",
            "description": "Incorrectly attach another customer's booking.",
        })
        self.assertEqual(response.status_code, 400)

    def test_support_history_is_customer_isolated(self):
        own = SupportTicket.objects.create(
            customer=self.customer, category="other", subject="Own", description="Private",
        )
        SupportTicket.objects.create(
            customer=self.other, category="other", subject="Other", description="Private",
        )
        self.client.force_authenticate(self.customer)
        response = self.client.get("/api/v1/support/tickets/")
        subjects = [ticket["subject"] for ticket in response.data["results"]]
        self.assertEqual(subjects, [own.subject])
