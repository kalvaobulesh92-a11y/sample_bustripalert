from datetime import timedelta
from decimal import Decimal
import uuid

from django.utils import timezone
from rest_framework.test import APITestCase

from apps.accounts.models import User
from apps.fleet.models import Bus
from apps.geography.models import Route, Stop
from apps.geography.models import RouteStop
from apps.journeys.models import Journey
from apps.bookings.models import Booking
from apps.protection.models import AlertEvent
from apps.protection.models import PassengerResponse
from .models import GPSUpdate


class GPSTrackingTests(APITestCase):
    def setUp(self):
        self.operator = User.objects.create_user(
            username="operator", email="operator@example.com", password="SafePass!234", role=User.Role.OPERATOR,
        )
        source = Stop.objects.create(name="Start", verified=True)
        destination = Stop.objects.create(name="End", verified=True)
        self.route = Route.objects.create(name="Route", source=source, destination=destination, verified=True)
        self.bus = Bus.objects.create(operator=self.operator, registration_number="TS09AA0001", capacity=1, seat_numbers=["A1"])
        self.journey = Journey.objects.create(bus=self.bus, route=self.route, departure_time=timezone.now() + timedelta(days=1))
        self.event_id = str(uuid.uuid4())
        self.payload = {
            "journey": self.journey.id,
            "event_id": self.event_id,
            "latitude": "17.385000",
            "longitude": "78.486700",
            "recorded_at": timezone.now().isoformat(),
        }

    def test_operator_gps_event_is_idempotent(self):
        self.client.force_authenticate(self.operator)
        url = "/api/v1/tracking/updates/"
        first = self.client.post(url, self.payload)
        duplicate = self.client.post(url, self.payload)
        self.assertEqual(first.status_code, 201)
        self.assertEqual(duplicate.status_code, 200)
        self.assertEqual(GPSUpdate.objects.count(), 1)

    def test_future_gps_timestamp_is_rejected(self):
        self.client.force_authenticate(self.operator)
        self.payload["recorded_at"] = (timezone.now() + timedelta(minutes=10)).isoformat()
        response = self.client.post("/api/v1/tracking/updates/", self.payload)
        self.assertEqual(response.status_code, 400)

    def test_operator_cannot_update_another_operators_journey(self):
        other = User.objects.create_user(
            username="other_operator", email="other@example.com", password="SafePass!234",
            role=User.Role.OPERATOR,
        )
        other_bus = Bus.objects.create(
            operator=other, registration_number="TS09AA0002", capacity=1, seat_numbers=["A1"],
        )
        other_journey = Journey.objects.create(
            bus=other_bus, route=self.route, departure_time=timezone.now() + timedelta(days=1),
        )
        self.client.force_authenticate(self.operator)
        response = self.client.post("/api/v1/tracking/updates/", {**self.payload, "journey": other_journey.id})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(GPSUpdate.objects.count(), 0)

    def test_operator_tracking_history_is_owner_scoped(self):
        other = User.objects.create_user(
            username="tracking_other",
            email="tracking_other@example.com",
            password="SafePass!234",
            role=User.Role.OPERATOR,
        )
        other_bus = Bus.objects.create(
            operator=other, registration_number="TS09TRACK02", capacity=1, seat_numbers=["A1"],
        )
        other_journey = Journey.objects.create(
            bus=other_bus, route=self.route, departure_time=timezone.now() + timedelta(days=1),
        )
        GPSUpdate.objects.create(
            journey=self.journey,
            event_id=uuid.uuid4(),
            latitude=Decimal("17.385000"),
            longitude=Decimal("78.486700"),
            recorded_at=timezone.now(),
        )
        GPSUpdate.objects.create(
            journey=other_journey,
            event_id=uuid.uuid4(),
            latitude=Decimal("17.386000"),
            longitude=Decimal("78.487700"),
            recorded_at=timezone.now(),
        )

        self.client.force_authenticate(self.operator)
        response = self.client.get("/api/v1/operator/tracking/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data["results"]), 1)
        self.assertEqual(response.data["results"][0]["journey"], self.journey.id)


class JourneyProtectionTests(APITestCase):
    def setUp(self):
        self.operator = User.objects.create_user(
            username="operator", email="operator@example.com", password="SafePass!234", role=User.Role.OPERATOR,
        )
        self.customer = User.objects.create_user(username="rider", email="rider@example.com", password="SafePass!234")
        self.stops = [
            Stop.objects.create(
                name=f"Stop {index}",
                latitude=Decimal("17.385000") + Decimal(index) / 1000,
                longitude=Decimal("78.486700"),
                verified=True,
            )
            for index in range(10)
        ]
        route = Route.objects.create(name="Protection route", source=self.stops[0], destination=self.stops[-1], verified=True)
        RouteStop.objects.bulk_create([
            RouteStop(route=route, stop=stop, sequence=index + 1)
            for index, stop in enumerate(self.stops)
        ])
        bus = Bus.objects.create(
            operator=self.operator, registration_number="TS09AA9999", capacity=1, seat_numbers=["A1"], verified=True,
        )
        self.journey = Journey.objects.create(
            bus=bus, route=route, departure_time=timezone.now() - timedelta(minutes=20), status=Journey.Status.RUNNING,
        )
        self.booking = Booking.objects.create(
            customer=self.customer,
            journey=self.journey,
            seat_number="A1",
            boarding_stop=self.stops[5],
            destination_stop=self.stops[-1],
            status=Booking.Status.CONFIRMED,
            payment_status=Booking.PaymentStatus.SIMULATED,
            hold_expires_at=None,
        )

    def test_fresh_gps_generates_nine_idempotent_simulated_boarding_stages(self):
        self.client.force_authenticate(self.operator)
        url = "/api/v1/tracking/updates/"
        last_payload = None
        for index, stop in enumerate(self.stops):
            last_payload = {
                "journey": self.journey.id,
                "event_id": str(uuid.uuid4()),
                "latitude": str(stop.latitude),
                "longitude": str(stop.longitude),
                "recorded_at": timezone.now().isoformat(),
            }
            response = self.client.post(url, last_payload)
            self.assertIn(response.status_code, (200, 201), response.data)
        boarding_events = AlertEvent.objects.filter(booking=self.booking, stage__startswith="boarding:")
        self.assertEqual(boarding_events.count(), 18)
        self.assertEqual(boarding_events.values("stage").distinct().count(), 9)
        duplicate = self.client.post(url, last_payload)
        self.assertEqual(duplicate.status_code, 200)
        self.assertEqual(boarding_events.count(), 18)

    def test_stale_gps_does_not_create_protection_events(self):
        self.client.force_authenticate(self.operator)
        self.payload = {
            "journey": self.journey.id,
            "event_id": str(uuid.uuid4()),
            "latitude": str(self.stops[0].latitude),
            "longitude": str(self.stops[0].longitude),
            "recorded_at": (timezone.now() - timedelta(minutes=10)).isoformat(),
        }
        response = self.client.post("/api/v1/tracking/updates/", self.payload)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(AlertEvent.objects.filter(booking=self.booking).count(), 0)

    def test_voice_and_sms_preferences_are_independent(self):
        self.customer.voice_alerts_enabled = False
        self.customer.sms_alerts_enabled = True
        self.customer.save(update_fields=("voice_alerts_enabled", "sms_alerts_enabled"))
        self.client.force_authenticate(self.operator)
        stop = self.stops[1]
        response = self.client.post("/api/v1/tracking/updates/", {
            "journey": self.journey.id,
            "event_id": str(uuid.uuid4()),
            "latitude": str(stop.latitude),
            "longitude": str(stop.longitude),
            "recorded_at": timezone.now().isoformat(),
        })
        self.assertEqual(response.status_code, 201)
        self.assertEqual(
            set(AlertEvent.objects.filter(booking=self.booking).values_list("channel", flat=True)),
            {AlertEvent.Channel.SMS},
        )

    def test_passenger_on_bus_stops_boarding_alerts(self):
        self.client.force_authenticate(self.customer)
        response = self.client.post(
            f"/api/v1/bookings/{self.booking.id}/responses/",
            {"action": PassengerResponse.Action.ON_BUS},
        )
        self.assertEqual(response.status_code, 200)
        self.booking.refresh_from_db()
        self.assertTrue(self.booking.boarding_alerts_stopped)

    def test_passenger_arrived_stops_destination_alerts(self):
        self.client.force_authenticate(self.customer)
        response = self.client.post(
            f"/api/v1/bookings/{self.booking.id}/responses/",
            {"action": PassengerResponse.Action.ARRIVED},
        )
        self.assertEqual(response.status_code, 200)
        self.booking.refresh_from_db()
        self.assertTrue(self.booking.destination_alerts_stopped)

    def test_passenger_can_pause_and_resume_alerts_without_reopening_completed_stages(self):
        self.client.force_authenticate(self.customer)
        url = f"/api/v1/bookings/{self.booking.id}/responses/"
        paused = self.client.post(url, {"action": PassengerResponse.Action.PAUSE_ALERTS})
        self.assertEqual(paused.status_code, 200)
        self.booking.refresh_from_db()
        self.assertTrue(self.booking.alerts_paused)

        self.client.post(url, {"action": PassengerResponse.Action.ON_BUS})
        self.client.post(url, {"action": PassengerResponse.Action.RESUME_ALERTS})
        self.booking.refresh_from_db()
        self.assertFalse(self.booking.alerts_paused)
        self.assertTrue(self.booking.boarding_alerts_stopped)

    def test_cancelled_reminders_cannot_be_resumed(self):
        self.client.force_authenticate(self.customer)
        url = f"/api/v1/bookings/{self.booking.id}/responses/"
        cancelled = self.client.post(url, {"action": PassengerResponse.Action.CANCEL_REMINDERS})
        resumed = self.client.post(url, {"action": PassengerResponse.Action.RESUME_ALERTS})
        self.assertEqual(cancelled.status_code, 200)
        self.assertEqual(resumed.status_code, 400)
        self.booking.refresh_from_db()
        self.assertIsNotNone(self.booking.reminders_cancelled_at)

    def test_paused_alerts_do_not_create_simulated_notifications(self):
        self.booking.alerts_paused = True
        self.booking.save(update_fields=("alerts_paused",))
        self.client.force_authenticate(self.operator)
        stop = self.stops[1]
        response = self.client.post("/api/v1/tracking/updates/", {
            "journey": self.journey.id,
            "event_id": str(uuid.uuid4()),
            "latitude": str(stop.latitude),
            "longitude": str(stop.longitude),
            "recorded_at": timezone.now().isoformat(),
        })
        self.assertEqual(response.status_code, 201)
        self.assertEqual(AlertEvent.objects.filter(booking=self.booking).count(), 0)

    def test_missed_bus_does_not_cancel_ticket_or_stop_alert_status_without_confirmation(self):
        self.client.force_authenticate(self.customer)
        response = self.client.post(
            f"/api/v1/bookings/{self.booking.id}/responses/",
            {"action": PassengerResponse.Action.MISSED_BUS},
        )
        self.assertEqual(response.status_code, 200)
        self.booking.refresh_from_db()
        self.assertEqual(self.booking.status, Booking.Status.CONFIRMED)
        self.assertFalse(self.booking.boarding_alerts_stopped)

    def test_customer_cannot_submit_a_response_for_another_customer(self):
        other = User.objects.create_user(username="other", email="other@example.com", password="SafePass!234")
        self.client.force_authenticate(other)
        response = self.client.post(
            f"/api/v1/bookings/{self.booking.id}/responses/",
            {"action": PassengerResponse.Action.ON_BUS},
        )
        self.assertEqual(response.status_code, 404)

    def test_alert_history_is_isolated_by_booking_owner(self):
        other = User.objects.create_user(username="other", email="other@example.com", password="SafePass!234")
        other_booking = Booking.objects.create(
            customer=other,
            journey=self.journey,
            seat_number="A2",
            status=Booking.Status.CONFIRMED,
            payment_status=Booking.PaymentStatus.SIMULATED,
            hold_expires_at=None,
        )
        AlertEvent.objects.create(
            booking=self.booking,
            stage="boarding:5",
            channel=AlertEvent.Channel.SMS,
            content="Own alert",
        )
        AlertEvent.objects.create(
            booking=other_booking,
            stage="boarding:5",
            channel=AlertEvent.Channel.SMS,
            content="Other passenger alert",
        )
        self.client.force_authenticate(self.customer)
        response = self.client.get("/api/v1/alerts/")
        contents = [event["content"] for event in response.data["results"]]
        self.assertEqual(contents, ["Own alert"])
