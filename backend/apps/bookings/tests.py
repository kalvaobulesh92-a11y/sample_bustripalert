from datetime import timedelta

from django.core.signing import Signer
from django.utils import timezone
from rest_framework.test import APITestCase

from apps.accounts.models import User
from apps.fleet.models import Bus
from apps.geography.models import Route, Stop
from apps.journeys.models import Journey
from .models import Booking


class BookingTests(APITestCase):
    def setUp(self):
        self.customer = User.objects.create_user(username="rider", email="rider@example.com", password="SafePass!234")
        self.other_customer = User.objects.create_user(username="other", email="other@example.com", password="SafePass!234")
        self.operator = User.objects.create_user(
            username="operator", email="operator@example.com", password="SafePass!234", role=User.Role.OPERATOR,
        )
        source = Stop.objects.create(name="Hyderabad", verified=True)
        destination = Stop.objects.create(name="Warangal", verified=True)
        route = Route.objects.create(name="Verified route", source=source, destination=destination, verified=True)
        self.bus = Bus.objects.create(
            operator=self.operator, registration_number="TS09AB1234", capacity=1, seat_numbers=["A1"], verified=True,
        )
        self.journey = Journey.objects.create(bus=self.bus, route=route, departure_time=timezone.now() + timedelta(days=1))
        self.url = "/api/v1/bookings/"
        self.payload = {"journey": self.journey.id, "seat_number": "A1"}

    def test_booking_requires_customer_authentication(self):
        response = self.client.post(self.url, self.payload)
        self.assertEqual(response.status_code, 401)

    def test_operator_cannot_use_customer_booking_endpoints(self):
        self.client.force_authenticate(self.operator)
        self.assertEqual(self.client.get(self.url).status_code, 403)
        self.assertEqual(self.client.post(self.url, self.payload).status_code, 403)

    def test_same_seat_cannot_be_booked_twice(self):
        self.client.force_authenticate(self.customer)
        first = self.client.post(self.url, self.payload)
        second = self.client.post(self.url, self.payload)
        self.assertEqual(first.status_code, 201)
        self.assertEqual(second.status_code, 409)
        self.assertEqual(Booking.objects.count(), 1)

    def test_customer_cannot_read_another_customers_booking(self):
        booking = Booking.objects.create(customer=self.customer, journey=self.journey, seat_number="A1")
        self.client.force_authenticate(self.other_customer)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["results"], [])
        self.assertNotIn(str(booking.ticket_code), str(response.data))

    def test_customer_cannot_cancel_or_pay_another_customers_booking(self):
        booking = Booking.objects.create(customer=self.customer, journey=self.journey, seat_number="A1")
        self.client.force_authenticate(self.other_customer)
        detail = self.client.get(f"/api/v1/bookings/{booking.id}/")
        cancel = self.client.post(f"/api/v1/bookings/{booking.id}/cancel/")
        payment = self.client.post(f"/api/v1/bookings/{booking.id}/simulate-payment/")
        self.assertEqual(detail.status_code, 404)
        self.assertEqual(cancel.status_code, 404)
        self.assertEqual(payment.status_code, 404)
        booking.refresh_from_db()
        self.assertEqual(booking.status, Booking.Status.PENDING_PAYMENT)
        self.assertEqual(booking.payment_status, Booking.PaymentStatus.NOT_PAID)

    def test_customer_can_read_own_booking_detail(self):
        booking = Booking.objects.create(customer=self.customer, journey=self.journey, seat_number="A1")
        self.client.force_authenticate(self.customer)
        response = self.client.get(f"/api/v1/bookings/{booking.id}/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["id"], booking.id)

    def test_confirmed_booking_returns_a_signed_qr_payload_valid_for_its_operator(self):
        booking = Booking.objects.create(
            customer=self.customer,
            journey=self.journey,
            seat_number="A1",
            status=Booking.Status.CONFIRMED,
            payment_status=Booking.PaymentStatus.SIMULATED,
            hold_expires_at=None,
        )
        self.client.force_authenticate(self.customer)
        details = self.client.get(f"/api/v1/bookings/{booking.id}/")
        payload = details.data["ticket_qr_payload"]
        self.assertTrue(payload)

        self.client.force_authenticate(self.operator)
        validated = self.client.post("/api/v1/operator/tickets/validate/", {"ticket_payload": payload})
        self.assertEqual(validated.status_code, 200)
        self.assertTrue(validated.data["valid"])
        self.assertEqual(validated.data["ticket_code"], str(booking.ticket_code))

    def test_pending_or_cancelled_booking_has_no_valid_qr_ticket(self):
        pending = Booking.objects.create(customer=self.customer, journey=self.journey, seat_number="A1")
        cancelled = Booking.objects.create(
            customer=self.customer,
            journey=self.journey,
            seat_number="A1",
            status=Booking.Status.CANCELLED,
            payment_status=Booking.PaymentStatus.SIMULATED,
            hold_expires_at=None,
        )
        self.client.force_authenticate(self.customer)
        pending_details = self.client.get(f"/api/v1/bookings/{pending.id}/")
        cancelled_details = self.client.get(f"/api/v1/bookings/{cancelled.id}/")
        self.assertIsNone(pending_details.data["ticket_qr_payload"])
        self.assertIsNone(cancelled_details.data["ticket_qr_payload"])

        self.client.force_authenticate(self.operator)
        for booking in (pending, cancelled):
            payload = Signer(salt="bustripalert.ticket").sign(str(booking.ticket_code))
            validated = self.client.post("/api/v1/operator/tickets/validate/", {"ticket_payload": payload})
            self.assertEqual(validated.status_code, 200)
            self.assertFalse(validated.data["valid"])

    def test_operator_booking_list_and_ticket_validation_are_tenant_scoped(self):
        own_booking = Booking.objects.create(
            customer=self.customer,
            journey=self.journey,
            seat_number="A1",
            status=Booking.Status.CONFIRMED,
            payment_status=Booking.PaymentStatus.SIMULATED,
            hold_expires_at=None,
        )
        other_operator = User.objects.create_user(
            username="other_operator", email="other-operator@example.com", password="SafePass!234",
            role=User.Role.OPERATOR,
        )
        other_bus = Bus.objects.create(
            operator=other_operator, registration_number="TS09AB5678", capacity=1, seat_numbers=["A1"],
        )
        other_journey = Journey.objects.create(
            bus=other_bus, route=self.journey.route, departure_time=timezone.now() + timedelta(days=2),
        )
        Booking.objects.create(
            customer=self.other_customer,
            journey=other_journey,
            seat_number="A1",
            status=Booking.Status.CONFIRMED,
            payment_status=Booking.PaymentStatus.SIMULATED,
            hold_expires_at=None,
        )

        self.client.force_authenticate(self.operator)
        listing = self.client.get("/api/v1/operator/bookings/")
        self.assertEqual(listing.status_code, 200)
        self.assertEqual([item["id"] for item in listing.data["results"]], [own_booking.id])
        self.assertNotIn("email", listing.data["results"][0])

        self.client.force_authenticate(self.customer)
        payload_response = self.client.get(f"/api/v1/bookings/{own_booking.id}/")
        self.client.force_authenticate(other_operator)
        validation = self.client.post(
            "/api/v1/operator/tickets/validate/",
            {"ticket_payload": payload_response.data["ticket_qr_payload"]},
        )
        self.assertEqual(validation.status_code, 404)

    def test_customer_cannot_access_operator_bookings_or_validate_tickets(self):
        self.client.force_authenticate(self.customer)
        listing = self.client.get("/api/v1/operator/bookings/")
        validation = self.client.post("/api/v1/operator/tickets/validate/", {"ticket_payload": "invalid"})
        self.assertEqual(listing.status_code, 403)
        self.assertEqual(validation.status_code, 403)

    def test_payment_simulator_is_explicit_and_never_charges(self):
        self.client.force_authenticate(self.customer)
        created = self.client.post(self.url, self.payload)
        booking_id = created.data["id"]
        response = self.client.post(f"/api/v1/bookings/{booking_id}/simulate-payment/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["status"], Booking.Status.CONFIRMED)
        self.assertEqual(response.data["payment_status"], Booking.PaymentStatus.SIMULATED)

    def test_expired_payment_hold_releases_the_seat(self):
        booking = Booking.objects.create(
            customer=self.customer,
            journey=self.journey,
            seat_number="A1",
            hold_expires_at=timezone.now() - timedelta(seconds=1),
        )
        self.client.force_authenticate(self.other_customer)
        response = self.client.post(self.url, self.payload)
        self.assertEqual(response.status_code, 201)
        booking.refresh_from_db()
        self.assertEqual(booking.status, Booking.Status.CANCELLED)
