import uuid
from datetime import timedelta

from django.contrib import admin
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APITestCase

from apps.accounts.models import User
from apps.bookings.models import Booking
from apps.fleet.models import Bus
from apps.geography.models import Route, RouteStop, Stop
from apps.journeys.models import Journey
from apps.protection.models import AlertEvent
from apps.protection.services import process_demo_gps_update
from apps.support.models import SupportTicket
from apps.tracking.models import GPSUpdate
from .models import (
    DemoAlertEvent,
    DemoBooking,
    DemoCallSimulation,
    DemoGPSUpdate,
    DemoPassengerResponse,
    DemoScenario,
    DemoSessionEvent,
    DemoSupportRequest,
)


@override_settings(BUS_TRIP_DEMO_CUSTOMER_USERNAME="bus_customer")
class InternalDemoScenarioTests(APITestCase):
    def setUp(self):
        self.operator = User.objects.create_user(
            username="demo-operator",
            email="demo-operator@example.test",
            password="SafePass!234",
            role=User.Role.OPERATOR,
        )
        self.demo_user = User.objects.create_user(
            username="bus_demo",
            email="demo@example.test",
            password="SafePass!234",
            role=User.Role.DEMO,
        )
        self.customer = User.objects.create_user(
            username="bus_customer",
            email="customer@example.test",
            password="SafePass!234",
            role=User.Role.CUSTOMER,
        )
        self.source = Stop.objects.create(
            name="Demo Source", latitude=17.0, longitude=78.0, verified=True,
        )
        self.destination = Stop.objects.create(
            name="Demo Destination", latitude=17.0, longitude=78.02, verified=True,
        )
        self.route = Route.objects.create(
            name="Verified Demo Route",
            source=self.source,
            destination=self.destination,
            verified=True,
            route_geometry={
                "type": "LineString",
                "coordinates": [[78.0 + index * 0.001, 17.0] for index in range(21)],
            },
        )
        RouteStop.objects.create(route=self.route, stop=self.source, sequence=1)
        RouteStop.objects.create(route=self.route, stop=self.destination, sequence=2)
        self.bus = Bus.objects.create(
            operator=self.operator,
            registration_number="TS 09 AB 1234",
            capacity=2,
            seat_numbers=["A1", "A2"],
            verified=True,
            active=True,
            demo_eligible=True,
        )
        self.journey = Journey.objects.create(
            bus=self.bus,
            route=self.route,
            departure_time=timezone.now() + timedelta(days=1),
            demo_eligible=True,
        )
        self.buses_url = "/api/v1/internal/demo/buses/"
        self.scenarios_url = "/api/v1/internal/demo/scenarios/"

    def test_internal_demo_can_search_only_explicitly_eligible_buses_and_journeys(self):
        self.client.force_authenticate(self.demo_user)
        response = self.client.get(self.buses_url, {"search": "ts-09 ab"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            [bus["registration_number"] for bus in response.data["results"]],
            ["TS 09 AB 1234"],
        )

        journeys = self.client.get(f"{self.buses_url}{self.bus.id}/journeys/")
        self.assertEqual(journeys.status_code, 200)
        self.assertEqual([item["id"] for item in journeys.data["results"]], [self.journey.id])
        self.assertEqual(
            [stop["stop"]["name"] for stop in journeys.data["results"][0]["route_details"]["ordered_stops"]],
            ["Demo Source", "Demo Destination"],
        )
        journey = journeys.data["results"][0]
        self.assertEqual(journey["source"], "Demo Source")
        self.assertEqual(journey["destination"], "Demo Destination")
        self.assertEqual(journey["bus_id"], self.bus.id)
        self.assertEqual(journey["journey_date"], self.journey.departure_time.date())
        self.assertTrue(journey["active"])
        self.assertTrue(journey["verified"])
        self.assertEqual(journey["demo_eligibility_status"], "ELIGIBLE")

    def test_bus_or_journey_without_explicit_demo_eligibility_is_not_listed(self):
        self.client.force_authenticate(self.demo_user)
        self.journey.demo_eligible = False
        self.journey.save(update_fields=("demo_eligible",))
        self.assertEqual(self.client.get(self.buses_url).data["results"], [])

    def test_bus_api_searches_names_and_normalized_registration_and_paginates(self):
        self.client.force_authenticate(self.demo_user)
        self.bus.bus_name = "Ganga Coach"
        self.bus.save(update_fields=("bus_name",))
        name_match = self.client.get(self.buses_url, {"search": "gAnGa"})
        self.assertEqual([bus["id"] for bus in name_match.data["results"]], [self.bus.id])
        self.assertEqual(name_match.data["results"][0]["bus_number"], "TS 09 AB 1234")
        self.assertEqual(name_match.data["results"][0]["bus_type"], None)
        self.assertEqual(name_match.data["results"][0]["operator"]["username"], self.operator.username)

        normalized_match = self.client.get(self.buses_url, {"search": "ts09ab"})
        self.assertEqual([bus["id"] for bus in normalized_match.data["results"]], [self.bus.id])

        for index in range(10):
            bus = Bus.objects.create(
                operator=self.operator,
                registration_number=f"TS 09 XY {index:04d}",
                capacity=2,
                seat_numbers=["A1", "A2"],
                verified=True,
                active=True,
                demo_eligible=True,
            )
            Journey.objects.create(
                bus=bus,
                route=self.route,
                departure_time=timezone.now() + timedelta(days=index + 2),
                demo_eligible=True,
            )
        first_page = self.client.get(self.buses_url)
        second_page = self.client.get(self.buses_url, {"page": 2})
        self.assertEqual(first_page.data["count"], 11)
        self.assertEqual(len(first_page.data["results"]), 10)
        self.assertIsNotNone(first_page.data["next"])
        self.assertEqual(len(second_page.data["results"]), 1)
        self.assertIsNotNone(second_page.data["previous"])

    def test_eligibility_status_explains_ineligible_existing_records(self):
        self.client.force_authenticate(self.demo_user)
        self.journey.demo_eligible = False
        self.journey.departure_time = timezone.now() - timedelta(minutes=1)
        self.journey.save(update_fields=("demo_eligible", "departure_time"))

        status = self.client.get("/api/v1/internal/demo/eligibility/")
        self.assertEqual(status.status_code, 200)
        self.assertEqual(status.data["counts"]["registered_buses"], 1)
        self.assertEqual(status.data["counts"]["eligible_buses"], 0)
        self.assertEqual(status.data["counts"]["private_journeys_not_demo_enabled"], 1)
        self.assertEqual(status.data["counts"]["past_scheduled_private_journeys"], 1)
        self.assertIn("not explicitly demo-enabled", status.data["message"])
        self.assertIn("already departed", status.data["message"])
        self.assertTrue(status.data["demo_customer_ready"])

    def test_invalid_route_geometry_is_reported_and_excluded(self):
        self.client.force_authenticate(self.demo_user)
        self.route.route_geometry = None
        self.route.save(update_fields=("route_geometry",))

        self.assertEqual(self.client.get(self.buses_url).data["results"], [])
        status = self.client.get("/api/v1/internal/demo/eligibility/")
        self.assertEqual(status.data["counts"]["candidate_journeys_with_invalid_route_data"], 1)
        self.assertIn("incomplete or invalid route geometry", status.data["message"])

    def test_invalid_bus_state_and_operator_relationship_are_rejected(self):
        self.client.force_authenticate(self.demo_user)
        for field, value in (("active", False), ("verified", False), ("demo_eligible", False)):
            with self.subTest(field=field):
                original = getattr(self.bus, field)
                setattr(self.bus, field, value)
                self.bus.save(update_fields=(field,))
                self.assertEqual(self.client.get(self.buses_url).data["results"], [])
                setattr(self.bus, field, original)
                self.bus.save(update_fields=(field,))

        other_operator = User.objects.create_user(
            username="different-journey-owner",
            email="different-journey-owner@example.test",
            password="SafePass!234",
            role=User.Role.OPERATOR,
        )
        self.journey.created_by = other_operator
        self.journey.save(update_fields=("created_by",))
        self.assertEqual(self.client.get(self.buses_url).data["results"], [])
        response = self.client.post(self.scenarios_url, {
            "name": "Journey owner mismatch",
            "bus": self.bus.id,
            "journey": self.journey.id,
        })
        self.assertEqual(response.status_code, 400)
        self.journey.created_by = None
        self.journey.save(update_fields=("created_by",))

        self.operator.role = User.Role.CUSTOMER
        self.operator.save(update_fields=("role",))
        self.assertEqual(self.client.get(self.buses_url).data["results"], [])
        response = self.client.post(self.scenarios_url, {
            "name": "Invalid owner",
            "bus": self.bus.id,
            "journey": self.journey.id,
        })
        self.assertEqual(response.status_code, 400)

    def test_django_admin_exposes_authorized_eligibility_controls(self):
        bus_admin = admin.site._registry[Bus]
        journey_admin = admin.site._registry[Journey]
        self.assertIn("demo_eligible", bus_admin.list_editable)
        self.assertIn("active", bus_admin.list_filter)
        self.assertIn("verified", bus_admin.list_filter)
        self.assertIn("demo_eligible", journey_admin.list_editable)
        self.assertIn("bus", journey_admin.list_filter)
        self.assertIn("route__verified", journey_admin.list_filter)
        self.assertIn("journey_active", journey_admin.list_display)

    def test_past_scheduled_journey_is_not_available_for_demo(self):
        self.client.force_authenticate(self.demo_user)
        self.journey.departure_time = timezone.now() - timedelta(minutes=1)
        self.journey.save(update_fields=("departure_time",))
        self.assertEqual(self.client.get(self.buses_url).data["results"], [])
        response = self.client.post(self.scenarios_url, {
            "name": "Past journey",
            "bus": self.bus.id,
            "journey": self.journey.id,
        })
        self.assertEqual(response.status_code, 400)

    def test_demo_simulation_is_gradual_and_never_mutates_production_records(self):
        production_booking = Booking.objects.create(
            customer=self.customer,
            journey=self.journey,
            seat_number="A1",
            boarding_stop=self.source,
            destination_stop=self.destination,
            status=Booking.Status.CONFIRMED,
        )
        original_booking_state = (
            production_booking.last_processed_stop_index,
            production_booking.last_destination_distance_m,
            production_booking.alerts_paused,
            production_booking.boarding_alerts_stopped,
            production_booking.destination_alerts_stopped,
        )
        self.client.force_authenticate(self.demo_user)
        created = self.client.post(self.scenarios_url, {
            "name": "Route rehearsal",
            "notes": "Isolated demo test.",
            "bus": self.bus.id,
            "journey": self.journey.id,
        })
        self.assertEqual(created.status_code, 201, created.data)
        scenario_id = created.data["id"]
        demo_booking = DemoBooking.objects.get(scenario_id=scenario_id)
        self.assertEqual(demo_booking.customer, self.customer)
        self.assertEqual(created.data["source_label"], "Demo Source")
        self.assertEqual(created.data["passenger_id"], self.customer.id)
        self.assertEqual(Journey.objects.get(pk=self.journey.pk).status, Journey.Status.SCHEDULED)

        control_url = f"{self.scenarios_url}{scenario_id}/control/"
        started = self.client.post(control_url, {"action": "start"})
        self.assertEqual(started.status_code, 200, started.data)
        self.assertEqual(started.data["status"], DemoScenario.Status.RUNNING)
        self.assertEqual(started.data["route_progress_percent"], 0.0)
        start_location = float(started.data["current_longitude"])

        self.client.post(control_url, {"action": "next_stop"})
        advanced = self.client.post(control_url, {"action": "advance"})
        self.assertEqual(advanced.status_code, 200, advanced.data)
        self.assertNotEqual(float(advanced.data["current_longitude"]), start_location)
        self.assertGreater(advanced.data["route_progress_percent"], 0)
        self.assertEqual(advanced.data["current_stop_index"], 0)

        for _ in range(9):
            final_update = self.client.post(control_url, {"action": "advance"})
        self.assertEqual(final_update.data["current_stop_index"], 1)
        self.assertEqual(final_update.data["route_progress_percent"], 100.0)
        self.assertEqual(DemoGPSUpdate.objects.filter(scenario_id=scenario_id).count(), 11)
        self.assertGreater(DemoAlertEvent.objects.filter(demo_booking=demo_booking).count(), 0)
        self.assertEqual(GPSUpdate.objects.filter(journey=self.journey).count(), 0)
        self.assertEqual(AlertEvent.objects.filter(booking=production_booking).count(), 0)
        production_booking.refresh_from_db()
        self.assertEqual(original_booking_state, (
            production_booking.last_processed_stop_index,
            production_booking.last_destination_distance_m,
            production_booking.alerts_paused,
            production_booking.boarding_alerts_stopped,
            production_booking.destination_alerts_stopped,
        ))
        self.client.force_authenticate(self.customer)
        visible = self.client.get("/api/v1/customer/demo/bookings/")
        self.assertEqual(visible.status_code, 200)
        self.assertEqual(len(visible.data["results"]), 1)
        self.assertEqual(
            visible.data["results"][0]["scenario"]["id"],
            scenario_id,
        )
        self.assertNotIn("notes", visible.data["results"][0]["scenario"])
        response = self.client.post(
            f"/api/v1/customer/demo/bookings/{demo_booking.id}/responses/",
            {"action": "pause_alerts"},
        )
        self.assertEqual(response.status_code, 200, response.data)
        demo_booking.refresh_from_db()
        production_booking.refresh_from_db()
        self.assertTrue(demo_booking.alerts_paused)
        self.assertFalse(production_booking.alerts_paused)
        self.assertEqual(DemoPassengerResponse.objects.filter(demo_booking=demo_booking).count(), 1)

    def test_route_movement_interpolates_by_distance_not_geometry_point_index(self):
        self.route.route_geometry = {
            "type": "LineString",
            "coordinates": [
                [78.0, 17.0],
                [78.001, 17.0],
                [78.01, 17.0],
                [78.02, 17.0],
            ],
        }
        self.route.save(update_fields=("route_geometry",))
        self.client.force_authenticate(self.demo_user)
        created = self.client.post(self.scenarios_url, {
            "name": "Distance-based movement",
            "bus": self.bus.id,
            "journey": self.journey.id,
        })
        self.assertEqual(created.status_code, 201, created.data)
        control_url = f"{self.scenarios_url}{created.data['id']}/control/"
        self.client.post(control_url, {"action": "start"})
        self.client.post(control_url, {"action": "next_stop"})

        first_tick = self.client.post(control_url, {"action": "advance"})

        self.assertEqual(first_tick.status_code, 200, first_tick.data)
        self.assertAlmostEqual(float(first_tick.data["current_longitude"]), 78.002, places=3)

    def test_lifecycle_and_simulated_calls_sms_and_support_are_persisted(self):
        self.customer.preferred_voice_language = User.VoiceLanguage.TELUGU
        self.customer.save(update_fields=("preferred_voice_language",))
        self.client.force_authenticate(self.demo_user)
        created = self.client.post(self.scenarios_url, {
            "name": "Communication lifecycle",
            "bus": self.bus.id,
            "journey": self.journey.id,
        })
        self.assertEqual(created.status_code, 201, created.data)
        scenario_id = created.data["id"]
        event_types = {event["event_type"] for event in created.data["lifecycle_events"]}
        self.assertTrue({
            DemoSessionEvent.Type.SESSION_CREATED,
            DemoSessionEvent.Type.BUS_SELECTED,
            DemoSessionEvent.Type.JOURNEY_SELECTED,
            DemoSessionEvent.Type.BOOKING_CREATED,
        }.issubset(event_types))

        control_url = f"{self.scenarios_url}{scenario_id}/control/"
        self.client.post(control_url, {"action": "start"})
        booking = DemoBooking.objects.get(scenario_id=scenario_id)
        voice_alert = DemoAlertEvent.objects.get(
            demo_booking=booking,
            channel=DemoAlertEvent.Channel.VOICE,
            stage="boarding:at",
        )
        sms_alert = DemoAlertEvent.objects.get(
            demo_booking=booking,
            channel=DemoAlertEvent.Channel.SMS,
            stage="boarding:at",
        )
        call = DemoCallSimulation.objects.get(alert_event=voice_alert)
        self.assertEqual(call.status, DemoCallSimulation.Status.RINGING)
        self.assertEqual(call.voice_language, User.VoiceLanguage.TELUGU)
        self.assertEqual(sms_alert.status, DemoAlertEvent.Status.DELIVERED_SIMULATED)

        self.client.force_authenticate(self.customer)
        other_customer = User.objects.create_user(
            username="call-owner-check",
            email="call-owner-check@example.test",
            password="SafePass!234",
            role=User.Role.CUSTOMER,
        )
        call_url = f"/api/v1/customer/demo/bookings/{booking.id}/calls/{call.id}/"
        self.client.force_authenticate(other_customer)
        self.assertEqual(self.client.post(call_url, {"action": "answer"}).status_code, 404)

        self.client.force_authenticate(self.customer)
        for action, expected_status in (
            ("answer", DemoCallSimulation.Status.CONNECTED),
            ("play_message", DemoCallSimulation.Status.MESSAGE_PLAYING),
            ("complete", DemoCallSimulation.Status.COMPLETED),
        ):
            response = self.client.post(call_url, {"action": action})
            self.assertEqual(response.status_code, 200, response.data)
            self.assertEqual(response.data["status"], expected_status)
        self.assertTrue(DemoSessionEvent.objects.filter(
            scenario_id=scenario_id,
            event_type=DemoSessionEvent.Type.CALL_COMPLETED,
            status=DemoSessionEvent.Status.SIMULATED,
        ).exists())
        failed_call = DemoCallSimulation.objects.filter(
            alert_event__demo_booking=booking,
            status=DemoCallSimulation.Status.RINGING,
        ).exclude(pk=call.pk).get()
        failed_call_response = self.client.post(
            f"/api/v1/customer/demo/bookings/{booking.id}/calls/{failed_call.id}/",
            {"action": "fail"},
        )
        self.assertEqual(failed_call_response.status_code, 200, failed_call_response.data)
        self.assertEqual(
            failed_call_response.data["status"],
            DemoCallSimulation.Status.FAILED,
        )

        support = self.client.post(
            f"/api/v1/customer/demo/bookings/{booking.id}/responses/",
            {"action": DemoPassengerResponse.Action.HUMAN_SUPPORT},
        )
        self.assertEqual(support.status_code, 200, support.data)
        self.assertEqual(DemoSupportRequest.objects.get(demo_booking=booking).status, "open")
        self.assertEqual(SupportTicket.objects.count(), 0)
        customer_booking = self.client.get("/api/v1/customer/demo/bookings/").data["results"][0]
        self.assertEqual(customer_booking["support_request"]["status"], "open")
        self.assertTrue(any(
            event["event_type"] == DemoSessionEvent.Type.HUMAN_SUPPORT
            for event in customer_booking["scenario"]["lifecycle_events"]
        ))

    def test_cancel_and_invalid_route_failure_are_terminal_and_visible(self):
        self.client.force_authenticate(self.demo_user)
        created = self.client.post(self.scenarios_url, {
            "name": "Cancelled session",
            "bus": self.bus.id,
            "journey": self.journey.id,
        })
        control_url = f"{self.scenarios_url}{created.data['id']}/control/"
        self.client.post(control_url, {"action": "start"})
        booking = DemoBooking.objects.get(scenario_id=created.data["id"])
        calls = DemoCallSimulation.objects.filter(
            alert_event__demo_booking=booking,
        )
        self.assertTrue(calls.exists())
        cancelled = self.client.post(control_url, {"action": "cancel"})
        self.assertEqual(cancelled.data["status"], DemoScenario.Status.CANCELLED)
        self.assertFalse(calls.exclude(status=DemoCallSimulation.Status.CANCELLED).exists())
        self.assertIn(
            DemoSessionEvent.Type.DEMO_CANCELLED,
            [event["event_type"] for event in cancelled.data["lifecycle_events"]],
        )
        self.client.force_authenticate(self.customer)
        self.assertEqual(
            self.client.post(
                f"/api/v1/customer/demo/bookings/{booking.id}/responses/",
                {"action": "pause_alerts"},
            ).status_code,
            400,
        )

        self.client.force_authenticate(self.demo_user)
        failed = self.client.post(self.scenarios_url, {
            "name": "Invalid route session",
            "bus": self.bus.id,
            "journey": self.journey.id,
        })
        failed_control_url = f"{self.scenarios_url}{failed.data['id']}/control/"
        self.client.post(failed_control_url, {"action": "start"})
        self.route.route_geometry = None
        self.route.save(update_fields=("route_geometry",))
        result = self.client.post(failed_control_url, {"action": "advance"})
        self.assertEqual(result.status_code, 200, result.data)
        self.assertEqual(result.data["status"], DemoScenario.Status.FAILED)
        self.assertIn(
            DemoSessionEvent.Type.DEMO_FAILED,
            [event["event_type"] for event in result.data["lifecycle_events"]],
        )

    def test_pausing_customer_alerts_cancels_ringing_demo_calls(self):
        self.client.force_authenticate(self.demo_user)
        created = self.client.post(self.scenarios_url, {
            "name": "Pause pending call",
            "bus": self.bus.id,
            "journey": self.journey.id,
        })
        self.client.post(
            f"{self.scenarios_url}{created.data['id']}/control/",
            {"action": "start"},
        )
        booking = DemoBooking.objects.get(scenario_id=created.data["id"])
        self.assertTrue(DemoCallSimulation.objects.filter(
            alert_event__demo_booking=booking,
            status=DemoCallSimulation.Status.RINGING,
        ).exists())

        self.client.force_authenticate(self.customer)
        response = self.client.post(
            f"/api/v1/customer/demo/bookings/{booking.id}/responses/",
            {"action": "pause_alerts"},
        )

        self.assertEqual(response.status_code, 200, response.data)
        self.assertFalse(DemoCallSimulation.objects.filter(
            alert_event__demo_booking=booking,
            status=DemoCallSimulation.Status.RINGING,
        ).exists())
        self.assertTrue(DemoSessionEvent.objects.filter(
            scenario_id=created.data["id"],
            event_type=DemoSessionEvent.Type.CALL_CANCELLED,
            status=DemoSessionEvent.Status.CANCELLED,
        ).exists())

    def test_scenario_uses_selected_route_stops_for_demo_booking(self):
        intermediate = Stop.objects.create(
            name="Demo Intermediate", latitude=17.0, longitude=78.01, verified=True,
        )
        RouteStop.objects.filter(route=self.route, stop=self.destination).update(sequence=3)
        RouteStop.objects.create(route=self.route, stop=intermediate, sequence=2)
        self.client.force_authenticate(self.demo_user)

        created = self.client.post(self.scenarios_url, {
            "name": "Selected passenger stops",
            "bus": self.bus.id,
            "journey": self.journey.id,
            "boarding_stop": intermediate.id,
            "destination_stop": self.destination.id,
        })

        self.assertEqual(created.status_code, 201, created.data)
        booking = DemoBooking.objects.get(scenario_id=created.data["id"])
        self.assertEqual(booking.boarding_stop, intermediate)
        self.assertEqual(booking.destination_stop, self.destination)
        self.assertEqual(created.data["boarding_stop_name"], "Demo Intermediate")
        self.assertEqual(created.data["destination_stop_name"], "Demo Destination")
        update = self.client.patch(
            f"{self.scenarios_url}{created.data['id']}/",
            {"boarding_stop": self.source.id},
        )
        self.assertEqual(update.status_code, 400)

    def test_scenario_rejects_stops_outside_or_reversed_on_selected_route(self):
        external_stop = Stop.objects.create(
            name="Unrelated Stop", latitude=17.1, longitude=78.1, verified=True,
        )
        self.client.force_authenticate(self.demo_user)
        base_payload = {
            "name": "Invalid selected stops",
            "bus": self.bus.id,
            "journey": self.journey.id,
        }

        outside_route = self.client.post(self.scenarios_url, {
            **base_payload,
            "boarding_stop": external_stop.id,
            "destination_stop": self.destination.id,
        })
        reversed_stops = self.client.post(self.scenarios_url, {
            **base_payload,
            "boarding_stop": self.destination.id,
            "destination_stop": self.source.id,
        })

        self.assertEqual(outside_route.status_code, 400)
        self.assertEqual(reversed_stops.status_code, 400)

    def test_destination_alert_thresholds_process_demo_positions_between_stops(self):
        self.client.force_authenticate(self.demo_user)
        created = self.client.post(self.scenarios_url, {
            "name": "Destination threshold rehearsal",
            "bus": self.bus.id,
            "journey": self.journey.id,
        })
        self.assertEqual(created.status_code, 201, created.data)
        control_url = f"{self.scenarios_url}{created.data['id']}/control/"
        self.client.post(control_url, {"action": "start"})
        booking = DemoBooking.objects.get(scenario_id=created.data["id"])

        self.assertTrue(DemoAlertEvent.objects.filter(
            demo_booking=booking, stage="destination:3km",
        ).exists())
        update = DemoGPSUpdate.objects.create(
            scenario_id=created.data["id"],
            event_id=uuid.uuid4(),
            latitude="17.000000",
            longitude="78.008000",
            recorded_at=timezone.now(),
        )
        process_demo_gps_update(update)

        self.assertTrue(DemoAlertEvent.objects.filter(
            demo_booking=booking, stage="destination:2km",
        ).exists())
        alert_count = DemoAlertEvent.objects.filter(demo_booking=booking).count()
        lifecycle_count = DemoSessionEvent.objects.filter(
            scenario_id=created.data["id"],
            event_type__in=(
                DemoSessionEvent.Type.BOARDING_ALERT,
                DemoSessionEvent.Type.DESTINATION_ALERT,
            ),
        ).count()
        process_demo_gps_update(update)
        self.assertEqual(DemoAlertEvent.objects.filter(demo_booking=booking).count(), alert_count)
        self.assertEqual(
            DemoSessionEvent.objects.filter(
                scenario_id=created.data["id"],
                event_type__in=(
                    DemoSessionEvent.Type.BOARDING_ALERT,
                    DemoSessionEvent.Type.DESTINATION_ALERT,
                ),
            ).count(),
            lifecycle_count,
        )

    def test_demo_scenarios_are_owner_scoped(self):
        scenario = DemoScenario.objects.create(
            owner=self.demo_user,
            name="Legacy scenario",
            source_label="Source",
            destination_label="Destination",
        )
        self.client.force_authenticate(self.demo_user)
        legacy_scenarios = self.client.get(self.scenarios_url)
        self.assertEqual(legacy_scenarios.status_code, 200)
        self.assertIsNone(legacy_scenarios.data["results"][0]["route_details"])
        other_demo = User.objects.create_user(
            username="other_demo",
            email="other-demo@example.test",
            password="SafePass!234",
            role=User.Role.DEMO,
        )
        self.client.force_authenticate(other_demo)
        self.assertEqual(self.client.get(self.scenarios_url).data["results"], [])
        self.assertEqual(self.client.get(f"{self.scenarios_url}{scenario.id}/").status_code, 404)
        self.assertEqual(
            self.client.post(
                f"{self.scenarios_url}{scenario.id}/control/",
                {"action": "start"},
            ).status_code,
            404,
        )

    def test_control_lifecycle_can_pause_resume_reverse_and_end_without_production_writes(self):
        self.client.force_authenticate(self.demo_user)
        created = self.client.post(self.scenarios_url, {
            "name": "Control lifecycle",
            "bus": self.bus.id,
            "journey": self.journey.id,
        })
        self.assertEqual(created.status_code, 201, created.data)
        control_url = f"{self.scenarios_url}{created.data['id']}/control/"
        self.assertEqual(self.client.post(control_url, {"action": "start"}).status_code, 200)
        self.assertEqual(self.client.post(control_url, {"action": "next_stop"}).status_code, 200)
        self.client.post(control_url, {"action": "advance"})
        self.assertEqual(self.client.post(control_url, {"action": "pause"}).status_code, 200)
        self.assertEqual(self.client.post(control_url, {"action": "advance"}).status_code, 400)
        self.assertEqual(self.client.post(control_url, {"action": "resume"}).status_code, 200)
        for _ in range(9):
            reached_destination = self.client.post(control_url, {"action": "advance"})
        self.assertEqual(reached_destination.data["current_stop_index"], 1)

        self.assertEqual(self.client.post(control_url, {"action": "previous_stop"}).status_code, 200)
        for _ in range(10):
            reached_source = self.client.post(control_url, {"action": "advance"})
        self.assertEqual(reached_source.data["current_stop_index"], 0)
        ended = self.client.post(control_url, {"action": "end"})
        self.assertEqual(ended.data["status"], DemoScenario.Status.COMPLETED)
        self.assertEqual(GPSUpdate.objects.filter(journey=self.journey).count(), 0)
        self.assertEqual(Journey.objects.get(pk=self.journey.pk).status, Journey.Status.SCHEDULED)

    def test_non_demo_users_cannot_access_internal_demo_apis(self):
        for role in (User.Role.CUSTOMER, User.Role.OPERATOR, User.Role.ADMIN):
            user = User.objects.create_user(
                username=f"user-{role}",
                email=f"additional-{role}@example.test",
                password="SafePass!234",
                role=role,
            )
            with self.subTest(role=role):
                self.client.force_authenticate(user)
                self.assertEqual(self.client.get(self.buses_url).status_code, 403)
                self.assertEqual(self.client.get(self.scenarios_url).status_code, 403)

    def test_customer_demo_booking_is_customer_scoped_and_responses_do_not_use_production_booking(self):
        self.client.force_authenticate(self.demo_user)
        created = self.client.post(self.scenarios_url, {
            "name": "Customer-visible demo",
            "bus": self.bus.id,
            "journey": self.journey.id,
        })
        self.assertEqual(created.status_code, 201, created.data)
        demo_booking = DemoBooking.objects.get(scenario_id=created.data["id"])
        other_customer = User.objects.create_user(
            username="other-customer",
            email="other-customer@example.test",
            password="SafePass!234",
            role=User.Role.CUSTOMER,
        )
        self.client.force_authenticate(other_customer)
        response = self.client.post(
            f"/api/v1/customer/demo/bookings/{demo_booking.id}/responses/",
            {"action": "pause_alerts"},
        )
        self.assertEqual(response.status_code, 404)
        self.assertEqual(self.client.get("/api/v1/customer/demo/bookings/").data["results"], [])

    def test_demo_human_support_response_is_logged_without_creating_production_ticket(self):
        self.client.force_authenticate(self.demo_user)
        created = self.client.post(self.scenarios_url, {
            "name": "Demo support request",
            "bus": self.bus.id,
            "journey": self.journey.id,
        })
        self.assertEqual(created.status_code, 201, created.data)
        booking = DemoBooking.objects.get(scenario_id=created.data["id"])

        self.client.force_authenticate(self.customer)
        response = self.client.post(
            f"/api/v1/customer/demo/bookings/{booking.id}/responses/",
            {"action": "human_support"},
        )

        self.assertEqual(response.status_code, 200, response.data)
        self.assertIn("No production support ticket was created", response.data["message"])
        self.assertEqual(
            DemoPassengerResponse.objects.filter(
                demo_booking=booking,
                action=DemoPassengerResponse.Action.HUMAN_SUPPORT,
            ).count(),
            1,
        )
        self.assertEqual(SupportTicket.objects.count(), 0)

    def test_anonymous_customer_demo_api_access_is_denied(self):
        self.assertEqual(self.client.get("/api/v1/customer/demo/bookings/").status_code, 401)
        self.assertEqual(self.client.get(self.buses_url).status_code, 401)
