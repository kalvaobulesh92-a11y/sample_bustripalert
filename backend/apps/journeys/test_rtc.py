import csv
import io
import json
import tempfile
import zipfile
from datetime import timedelta
from pathlib import Path
from uuid import uuid4

from django.core.management import call_command, CommandError
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APITestCase

from apps.accounts.models import User
from apps.geography.models import Route, RouteStop, Stop
from .integrations import integration_for
from .integrations.live import match_live_vehicle
from .models import Journey, RTCFeed, RTCFeedImportAttempt, RTCService


class RTCJourneyAPITests(APITestCase):
    def setUp(self):
        self.operator = User.objects.create_user(
            username="rtc_operator",
            email="rtc_operator@example.test",
            password="SafePass!234",
            role=User.Role.OPERATOR,
        )
        self.aps_service = self.make_service("APSRTC", "APS-101", "City Express")
        self.tgs_service = self.make_service("TGSRTC", "TGS-202", "Telangana Express")

    def make_service(self, provider, code, name, verified=True):
        feed = RTCFeed.objects.create(
            provider=provider,
            version=f"version-{code}",
            source_url=f"https://example.test/{provider.lower()}",
            attribution=f"Test attribution for {provider}",
            rights_confirmed=True,
        )
        origin = Stop.objects.create(name=f"{code} Origin", verified=verified)
        middle = Stop.objects.create(name=f"{code} Middle", verified=verified)
        destination = Stop.objects.create(name=f"{code} Destination", verified=verified)
        route = Route.objects.create(
            name=f"{code} route", source=origin, destination=destination, verified=verified,
        )
        RouteStop.objects.bulk_create([
            RouteStop(route=route, stop=origin, sequence=1),
            RouteStop(route=route, stop=middle, sequence=2),
            RouteStop(route=route, stop=destination, sequence=3),
        ])
        service_date = timezone.localdate() + timedelta(days=7)
        return RTCService.objects.create(
            feed=feed,
            service_code=code,
            service_name=name,
            external_route_id=f"route-{code}",
            external_trip_id=f"trip-{code}",
            external_service_id=f"schedule-{code}",
            route=route,
            stop_times=[
                {"sequence": 1, "stop_id": "origin", "name": origin.name, "arrival_time": "08:00:00", "departure_time": "08:05:00"},
                {"sequence": 2, "stop_id": "middle", "name": middle.name, "arrival_time": "10:00:00", "departure_time": "10:05:00"},
                {"sequence": 3, "stop_id": "destination", "name": destination.name, "arrival_time": "12:00:00", "departure_time": "12:00:00"},
            ],
            route_geometry=[{"latitude": "17.0", "longitude": "78.0"}],
            service_calendar={
                "start_date": service_date.isoformat(),
                "end_date": service_date.isoformat(),
                "service_days": [service_date.weekday()],
                "exceptions": {},
            },
            search_document=f"{code} {name} {route.name} {origin.name} {destination.name}",
            is_verified=verified,
        )

    def create_rtc_journey(self, service):
        service_date = timezone.localdate() + timedelta(days=7)
        response = self.client.post("/api/v1/operator/rtc-journeys/", {
            "service": service.id,
            "journey_date": service_date.isoformat(),
            "departure_time": "08:05:00",
            "arrival_date": service_date.isoformat(),
            "arrival_time": "12:00:00",
            "seat_capacity": 2,
            "seat_numbers": ["BTA-1", "BTA-2"],
        }, format="json")
        return response, service_date

    def test_operator_search_is_scoped_to_provider_and_verified_services(self):
        hidden = self.make_service("APSRTC", "HIDDEN", "Unverified", verified=False)
        self.client.force_authenticate(self.operator)

        apsrtc = self.client.get("/api/v1/operator/rtc-services/?provider=APSRTC&search=City")
        tgsrtc = self.client.get("/api/v1/operator/rtc-services/?provider=TGSRTC")
        self.assertEqual(apsrtc.status_code, 200)
        self.assertEqual([item["id"] for item in apsrtc.data["results"]], [self.aps_service.id])
        self.assertEqual(tgsrtc.status_code, 200)
        self.assertEqual([item["id"] for item in tgsrtc.data["results"]], [self.tgs_service.id])
        self.assertNotIn(hidden.id, [item["id"] for item in apsrtc.data["results"]])
        self.assertEqual(apsrtc.data["results"][0]["live_gps_status"], "LIVE_GPS_UNAVAILABLE")
        self.assertEqual(
            self.client.get("/api/v1/operator/rtc-services/?provider=UNKNOWN").status_code,
            400,
        )
        self.assertIn("external_trip_id", apsrtc.data["results"][0])
        no_match = self.client.get("/api/v1/operator/rtc-services/?provider=APSRTC&search=not-a-service")
        self.assertEqual(no_match.status_code, 200)
        self.assertEqual(no_match.data["count"], 0)
        self.assertEqual(no_match.data["results"], [])

        unavailable = self.client.post("/api/v1/operator/rtc-journeys/", {
            "service": hidden.id,
            "journey_date": (timezone.localdate() + timedelta(days=7)).isoformat(),
            "departure_time": "08:05:00",
            "seat_capacity": 1,
            "seat_numbers": ["BTA-1"],
        }, format="json")
        self.assertEqual(unavailable.status_code, 400)

    def test_service_search_covers_identifiers_names_routes_and_endpoints(self):
        self.client.force_authenticate(self.operator)
        searches = (
            "aps 101",
            "cityexpress",
            "APS-101 route",
            "APS 101 origin",
            "APS-101 Destination",
            "schedule-APS-101",
            "trip-APS-101",
        )
        for search in searches:
            with self.subTest(search=search):
                response = self.client.get(
                    "/api/v1/operator/rtc-services/",
                    {"provider": "APSRTC", "search": search},
                )
                self.assertEqual(response.status_code, 200, response.data)
                self.assertEqual([item["id"] for item in response.data["results"]], [self.aps_service.id])

    def test_service_listing_is_paginated(self):
        self.client.force_authenticate(self.operator)
        for index in range(10):
            self.make_service("APSRTC", f"APS-{300 + index}", f"Additional Service {index}")

        first_page = self.client.get("/api/v1/operator/rtc-services/?provider=APSRTC")
        self.assertEqual(first_page.status_code, 200)
        self.assertEqual(first_page.data["count"], 11)
        self.assertEqual(len(first_page.data["results"]), 10)
        self.assertIsNotNone(first_page.data["next"])

        second_page = self.client.get("/api/v1/operator/rtc-services/?provider=APSRTC&page=2")
        self.assertEqual(second_page.status_code, 200)
        self.assertEqual(len(second_page.data["results"]), 1)
        self.assertIsNotNone(second_page.data["previous"])

    def test_missing_active_provider_feed_is_distinct_from_no_search_matches(self):
        self.client.force_authenticate(self.operator)
        RTCFeed.objects.filter(provider=RTCFeed.Provider.APSRTC).update(is_active=False)

        response = self.client.get("/api/v1/operator/rtc-services/?provider=APSRTC")
        self.assertEqual(response.status_code, 503)
        self.assertIn("No active official APSRTC service feed", response.data["detail"])

    def test_feed_status_reports_import_health_and_tgsrtc_is_independent(self):
        self.client.force_authenticate(self.operator)
        apsrtc = self.client.get("/api/v1/operator/rtc-feed-status/?provider=APSRTC")
        tgsrtc = self.client.get("/api/v1/operator/rtc-feed-status/?provider=TGSRTC")
        self.assertEqual(apsrtc.status_code, 200)
        self.assertEqual(apsrtc.data["source_type"], "OFFICIAL")
        self.assertEqual(apsrtc.data["import_status"], "READY")
        self.assertEqual(apsrtc.data["record_count"], 1)
        self.assertEqual(apsrtc.data["verified_record_count"], 1)
        self.assertIsNotNone(apsrtc.data["last_successful_update"])
        self.assertEqual(tgsrtc.data["import_status"], "READY")

        RTCFeed.objects.filter(provider=RTCFeed.Provider.APSRTC).update(is_active=False)
        unavailable_apsrtc = self.client.get("/api/v1/operator/rtc-feed-status/?provider=APSRTC")
        available_tgsrtc = self.client.get("/api/v1/operator/rtc-feed-status/?provider=TGSRTC")
        self.assertEqual(unavailable_apsrtc.data["import_status"], "UNAVAILABLE")
        self.assertEqual(unavailable_apsrtc.data["record_count"], 0)
        self.assertIn("Official APSRTC dataset unavailable", unavailable_apsrtc.data["reason_for_failure"])
        self.assertEqual(available_tgsrtc.data["import_status"], "READY")

    def test_feed_status_exposes_latest_import_failure_reason(self):
        RTCFeed.objects.filter(provider=RTCFeed.Provider.APSRTC).update(is_active=False)
        RTCFeedImportAttempt.objects.create(
            provider=RTCFeed.Provider.APSRTC,
            source_type=RTCFeed.SourceType.OFFICIAL,
            status=RTCFeedImportAttempt.Status.FAILED,
            failure_reason="GTFS archive is missing trips.txt.",
            completed_at=timezone.now(),
        )
        self.client.force_authenticate(self.operator)

        status_response = self.client.get("/api/v1/operator/rtc-feed-status/?provider=APSRTC")
        self.assertEqual(status_response.data["import_status"], "FAILED")
        self.assertEqual(status_response.data["reason_for_failure"], "GTFS archive is missing trips.txt.")

    def test_community_services_are_separate_and_carry_required_disclaimer(self):
        community_service = self.make_service("APSRTC", "COMM-1", "Community service")
        community_service.feed.source_type = RTCFeed.SourceType.COMMUNITY
        community_service.feed.source_name = "Community GTFS test fixture"
        community_service.feed.license_name = "Test CC license"
        community_service.feed.license_url = "https://example.test/license"
        community_service.feed.save(update_fields=(
            "source_type", "source_name", "license_name", "license_url",
        ))
        self.client.force_authenticate(self.operator)

        official = self.client.get("/api/v1/operator/rtc-services/?provider=APSRTC")
        community = self.client.get(
            "/api/v1/operator/rtc-services/?provider=APSRTC&source_type=COMMUNITY",
        )
        self.assertEqual([item["id"] for item in official.data["results"]], [self.aps_service.id])
        self.assertEqual([item["id"] for item in community.data["results"]], [community_service.id])
        community_data = community.data["results"][0]
        self.assertEqual(community_data["source_type"], "COMMUNITY")
        self.assertEqual(
            community_data["source_notice"],
            "Unofficial community data – not verified or endorsed by APSRTC.",
        )
        journey, _service_date = self.create_rtc_journey(community_service)
        self.assertEqual(journey.status_code, 201, journey.data)
        self.assertEqual(
            journey.data["rtc_source_notice"],
            "Unofficial community data – not verified or endorsed by APSRTC.",
        )

    def test_rtc_journey_uses_manual_schedule_and_bustripalert_seat_inventory(self):
        self.client.force_authenticate(self.operator)
        response, service_date = self.create_rtc_journey(self.aps_service)

        self.assertEqual(response.status_code, 201, response.data)
        journey = Journey.objects.get(pk=response.data["id"])
        self.assertIsNone(journey.bus_id)
        self.assertEqual(journey.created_by_id, self.operator.id)
        self.assertEqual(journey.rtc_service_id, self.aps_service.id)
        self.assertEqual(journey.route_id, self.aps_service.route_id)
        self.assertEqual(journey.departure_time.date(), service_date)
        self.assertEqual(journey.seat_capacity, 2)
        self.assertEqual(journey.seat_numbers, ["BTA-1", "BTA-2"])
        self.assertEqual(response.data["gps_status"], "LIVE_GPS_UNAVAILABLE")
        self.assertEqual(response.data["journey_source"], "rtc")
        self.assertEqual(response.data["seat_capacity"], 2)

        public = self.client.get("/api/v1/journeys/?query=City%20Express")
        self.assertEqual(public.status_code, 200)
        self.assertEqual([item["id"] for item in public.data["results"]], [journey.id])
        self.assertEqual(
            [item["stop"]["name"] for item in public.data["results"][0]["route_details"]["ordered_stops"]],
            ["APS-101 Origin", "APS-101 Middle", "APS-101 Destination"],
        )
        by_service_identifier = self.client.get("/api/v1/journeys/?query=APS-101")
        by_source_date = self.client.get("/api/v1/journeys/", {
            "source": "APS-101 Origin",
            "date": service_date.isoformat(),
        })
        self.assertEqual([item["id"] for item in by_service_identifier.data["results"]], [journey.id])
        self.assertEqual([item["id"] for item in by_source_date.data["results"]], [journey.id])

    def test_customer_can_book_rtc_seats_and_only_owning_operator_sees_booking(self):
        self.client.force_authenticate(self.operator)
        journey_response, _ = self.create_rtc_journey(self.aps_service)
        self.assertEqual(journey_response.status_code, 201, journey_response.data)
        customer = User.objects.create_user(
            username="rtc_customer",
            email="rtc_customer@example.test",
            password="SafePass!234",
            role=User.Role.CUSTOMER,
        )
        self.client.force_authenticate(customer)
        booking = self.client.post("/api/v1/bookings/", {
            "journey": journey_response.data["id"],
            "seat_number": "BTA-1",
        }, format="json")
        self.assertEqual(booking.status_code, 201, booking.data)
        paid = self.client.post(
            f"/api/v1/bookings/{booking.data['id']}/simulate-payment/",
            format="json",
        )
        self.assertEqual(paid.status_code, 200, paid.data)
        self.assertTrue(paid.data["ticket_qr_payload"])

        self.client.force_authenticate(self.operator)
        listed = self.client.get("/api/v1/operator/bookings/")
        self.assertEqual(listed.status_code, 200)
        self.assertEqual([item["id"] for item in listed.data["results"]], [booking.data["id"]])
        validation = self.client.post("/api/v1/operator/tickets/validate/", {
            "ticket_payload": paid.data["ticket_qr_payload"],
        }, format="json")
        self.assertEqual(validation.status_code, 200)
        self.assertTrue(validation.data["valid"])

        other_operator = User.objects.create_user(
            username="other_rtc_ticket_operator",
            email="other_rtc_ticket_operator@example.test",
            password="SafePass!234",
            role=User.Role.OPERATOR,
        )
        self.client.force_authenticate(other_operator)
        self.assertEqual(self.client.get("/api/v1/operator/bookings/").data["results"], [])
        self.assertEqual(
            self.client.post("/api/v1/operator/tickets/validate/", {
                "ticket_payload": paid.data["ticket_qr_payload"],
            }, format="json").status_code,
            404,
        )

    def test_journey_linked_to_inactive_feed_is_not_bookable(self):
        self.client.force_authenticate(self.operator)
        journey_response, _ = self.create_rtc_journey(self.aps_service)
        self.assertEqual(journey_response.status_code, 201, journey_response.data)
        self.aps_service.feed.is_active = False
        self.aps_service.feed.save(update_fields=("is_active",))

        customer = User.objects.create_user(
            username="inactive_feed_customer",
            email="inactive_feed_customer@example.test",
            password="SafePass!234",
            role=User.Role.CUSTOMER,
        )
        self.client.force_authenticate(customer)
        booking = self.client.post("/api/v1/bookings/", {
            "journey": journey_response.data["id"],
            "seat_number": "BTA-1",
        }, format="json")
        self.assertEqual(booking.status_code, 400)
        self.assertIn("not currently bookable", str(booking.data))

    def test_rtc_date_seats_and_duplicate_creation_are_validated(self):
        self.client.force_authenticate(self.operator)
        response, service_date = self.create_rtc_journey(self.tgs_service)
        self.assertEqual(response.status_code, 201, response.data)

        duplicate = self.client.post("/api/v1/operator/rtc-journeys/", {
            "service": self.tgs_service.id,
            "journey_date": service_date.isoformat(),
            "departure_time": "08:05:00",
            "arrival_time": "12:00:00",
            "seat_capacity": 2,
            "seat_numbers": ["BTA-1", "BTA-2"],
        }, format="json")
        self.assertEqual(duplicate.status_code, 400)
        self.assertEqual(Journey.objects.filter(rtc_service=self.tgs_service).count(), 1)

        not_operating_date = service_date + timedelta(days=1)
        invalid_date = self.client.post("/api/v1/operator/rtc-journeys/", {
            "service": self.tgs_service.id,
            "journey_date": not_operating_date.isoformat(),
            "departure_time": "08:05:00",
            "seat_capacity": 2,
            "seat_numbers": ["BTA-1", "BTA-2"],
        }, format="json")
        self.assertEqual(invalid_date.status_code, 400)

        invalid_layout = self.client.post("/api/v1/operator/rtc-journeys/", {
            "service": self.tgs_service.id,
            "journey_date": service_date.isoformat(),
            "departure_time": "09:05:00",
            "seat_capacity": 2,
            "seat_numbers": ["BTA-1", "BTA-1"],
        }, format="json")
        self.assertEqual(invalid_layout.status_code, 400)

    def test_operator_journeys_are_owned_and_rtc_schedules_cannot_be_edited(self):
        self.client.force_authenticate(self.operator)
        created, _ = self.create_rtc_journey(self.aps_service)
        self.assertEqual(created.status_code, 201, created.data)

        other_operator = User.objects.create_user(
            username="other_rtc_operator",
            email="other_rtc_operator@example.test",
            password="SafePass!234",
            role=User.Role.OPERATOR,
        )
        self.client.force_authenticate(other_operator)
        self.assertEqual(
            self.client.get(f"/api/v1/operator/journeys/{created.data['id']}/").status_code,
            404,
        )

        self.client.force_authenticate(self.operator)
        changed = self.client.patch(
            f"/api/v1/operator/journeys/{created.data['id']}/",
            {"route": self.tgs_service.route_id},
            format="json",
        )
        self.assertEqual(changed.status_code, 400)

    def test_manual_gps_and_anonymous_rtc_service_search_are_denied(self):
        self.assertIn(
            self.client.get("/api/v1/operator/rtc-services/?provider=APSRTC").status_code,
            (401, 403),
        )
        self.assertIn(
            self.client.get("/api/v1/operator/rtc-feed-status/?provider=APSRTC").status_code,
            (401, 403),
        )
        self.client.force_authenticate(self.operator)
        created, _ = self.create_rtc_journey(self.aps_service)
        self.assertEqual(created.status_code, 201, created.data)

        gps = self.client.post("/api/v1/tracking/updates/", {
            "journey": created.data["id"],
            "event_id": str(uuid4()),
            "latitude": "17.000000",
            "longitude": "78.000000",
            "recorded_at": timezone.now().isoformat(),
        }, format="json")
        self.assertEqual(gps.status_code, 400)
        self.assertIn("authorized feed", str(gps.data))


class RTCImporterTests(TestCase):
    def make_gtfs_archive(self, path):
        tables = {
            "routes.txt": [
                {"route_id": "R1", "route_short_name": "T1", "route_long_name": "Test Line"},
            ],
            "trips.txt": [
                {"route_id": "R1", "service_id": "WEEK", "trip_id": "TRIP1", "shape_id": "SH1", "trip_headsign": "Destination"},
            ],
            "stops.txt": [
                {"stop_id": "S1", "stop_name": "Origin", "stop_desc": "Start", "stop_lat": "17.0", "stop_lon": "78.0", "location_type": "0"},
                {"stop_id": "S2", "stop_name": "Middle", "stop_desc": "Midpoint", "stop_lat": "17.1", "stop_lon": "78.1", "location_type": "0"},
                {"stop_id": "S3", "stop_name": "Destination", "stop_desc": "End", "stop_lat": "17.2", "stop_lon": "78.2", "location_type": "0"},
            ],
            "stop_times.txt": [
                {"trip_id": "TRIP1", "arrival_time": "10:00:00", "departure_time": "10:05:00", "stop_id": "S2", "stop_sequence": "2"},
                {"trip_id": "TRIP1", "arrival_time": "08:00:00", "departure_time": "08:05:00", "stop_id": "S1", "stop_sequence": "1"},
                {"trip_id": "TRIP1", "arrival_time": "12:00:00", "departure_time": "12:00:00", "stop_id": "S3", "stop_sequence": "3"},
            ],
            "shapes.txt": [
                {"shape_id": "SH1", "shape_pt_lat": "17.2", "shape_pt_lon": "78.2", "shape_pt_sequence": "2"},
                {"shape_id": "SH1", "shape_pt_lat": "17.0", "shape_pt_lon": "78.0", "shape_pt_sequence": "1"},
            ],
            "calendar.txt": [
                {"service_id": "WEEK", "monday": "1", "tuesday": "1", "wednesday": "1", "thursday": "1", "friday": "1", "saturday": "1", "sunday": "1", "start_date": "20260101", "end_date": "20271231"},
            ],
            "calendar_dates.txt": [],
        }
        with zipfile.ZipFile(path, "w") as archive:
            for filename, rows in tables.items():
                if not rows:
                    continue
                output = io.StringIO(newline="")
                writer = csv.DictWriter(output, fieldnames=rows[0].keys())
                writer.writeheader()
                writer.writerows(rows)
                archive.writestr(filename, output.getvalue())

    def test_tgsrtc_gtfs_import_preserves_order_attribution_and_is_idempotent(self):
        with tempfile.TemporaryDirectory() as directory:
            archive_path = Path(directory) / "tgsrtc.zip"
            self.make_gtfs_archive(archive_path)

            with self.assertRaises(CommandError):
                call_command("import_tgsrtc_gtfs", feed=str(archive_path), stdout=io.StringIO())
            self.assertEqual(RTCFeed.objects.count(), 0)

            call_command(
                "import_tgsrtc_gtfs",
                feed=str(archive_path),
                accept_tgsrtc_terms=True,
                stdout=io.StringIO(),
            )
            call_command(
                "import_tgsrtc_gtfs",
                feed=str(archive_path),
                accept_tgsrtc_terms=True,
                stdout=io.StringIO(),
            )

        self.assertEqual(RTCFeed.objects.count(), 1)
        service = RTCService.objects.get()
        self.assertTrue(service.is_verified)
        self.assertEqual(service.feed.attribution, "Contains data provided by TGSRTC")
        self.assertEqual(service.feed.source_type, RTCFeed.SourceType.OFFICIAL)
        self.assertEqual(
            RTCFeedImportAttempt.objects.filter(
                provider=RTCFeed.Provider.TGSRTC,
                status=RTCFeedImportAttempt.Status.FAILED,
            ).count(),
            1,
        )
        successful_attempt = RTCFeedImportAttempt.objects.filter(
            provider=RTCFeed.Provider.TGSRTC,
            status=RTCFeedImportAttempt.Status.SUCCEEDED,
        ).first()
        self.assertIsNotNone(successful_attempt)
        self.assertEqual(successful_attempt.record_count, 1)
        self.assertEqual(successful_attempt.version, service.feed.version)
        self.assertEqual([item["name"] for item in service.stop_times], ["Origin", "Middle", "Destination"])
        self.assertEqual(service.route_geometry[0]["latitude"], "17.000000")
        self.assertEqual(service.route.route_stops.count(), 3)

    def test_apsrtc_import_starts_unverified_and_retry_succeeds_after_bad_feed(self):
        with tempfile.TemporaryDirectory() as directory:
            feed_path = Path(directory) / "apsrtc.json"
            feed_path.write_text("{ invalid", encoding="utf-8")
            with self.assertRaises(CommandError):
                call_command(
                    "import_apsrtc_feed",
                    feed=str(feed_path),
                    source_url="https://example.test/apsrtc",
                    attribution="Authorized test feed",
                    confirm_authorized_use=True,
                    stdout=io.StringIO(),
                )
            self.assertEqual(RTCFeed.objects.count(), 0)

            feed_path.write_text(json.dumps({
                "services": [{
                    "service_id": "A1",
                    "service_name": "Authorized Test Service",
                    "route_id": "AR1",
                    "trip_id": "AT1",
                    "route_name": "Test Origin to Test Destination",
                    "stops": [
                        {"id": "AS1", "name": "Test Origin", "arrival_time": "08:00:00"},
                        {"id": "AS2", "name": "Test Destination", "arrival_time": "09:00:00"},
                    ],
                    "calendar": {"service_days": [0, 1, 2, 3, 4, 5, 6]},
                }],
            }), encoding="utf-8")
            call_command(
                "import_apsrtc_feed",
                feed=str(feed_path),
                source_url="https://example.test/apsrtc",
                attribution="Authorized test feed",
                confirm_authorized_use=True,
                stdout=io.StringIO(),
            )

        service = RTCService.objects.get()
        self.assertFalse(service.is_verified)
        self.assertFalse(service.route.verified)
        self.assertEqual(service.stop_times[0]["name"], "Test Origin")
        self.assertEqual(service.feed.source_type, RTCFeed.SourceType.AUTHORIZED)
        self.assertTrue(RTCFeedImportAttempt.objects.filter(
            provider=RTCFeed.Provider.APSRTC,
            status=RTCFeedImportAttempt.Status.FAILED,
        ).exists())
        successful_attempt = RTCFeedImportAttempt.objects.get(
            provider=RTCFeed.Provider.APSRTC,
            status=RTCFeedImportAttempt.Status.SUCCEEDED,
        )
        self.assertEqual(successful_attempt.record_count, 1)
        self.assertEqual(successful_attempt.version, service.feed.version)
        self.assertIsNotNone(service.feed.last_successful_update)

    def test_apsrtc_community_gtfs_import_is_licensed_separate_and_idempotent(self):
        with tempfile.TemporaryDirectory() as directory:
            feed_path = Path(directory) / "community-apsrtc.zip"
            self.make_gtfs_archive(feed_path)
            options = {
                "feed": str(feed_path),
                "source_url": "https://community.example.test/apsrtc-gtfs",
                "source_name": "Community transit data contributors",
                "attribution": "Attribution required by CC BY 4.0",
                "license_name": "CC BY 4.0",
                "license_url": "https://creativecommons.org/licenses/by/4.0/",
                "data_as_of": "2026-10-31",
                "freshness_note": "Reviewed source release date and update history.",
                "confirm_authorized_use": True,
                "confirm_community_licence": True,
                "stdout": io.StringIO(),
            }
            call_command("import_apsrtc_community_gtfs", **options)
            feed = RTCFeed.objects.get()
            first_update = feed.last_successful_update
            call_command("import_apsrtc_community_gtfs", **options)

        feed.refresh_from_db()
        service = RTCService.objects.get()
        self.assertEqual(RTCFeed.objects.count(), 1)
        self.assertEqual(RTCService.objects.count(), 1)
        self.assertEqual(feed.source_type, RTCFeed.SourceType.COMMUNITY)
        self.assertEqual(feed.license_name, "CC BY 4.0")
        self.assertEqual(feed.data_as_of.isoformat(), "2026-10-31")
        self.assertGreaterEqual(feed.last_successful_update, first_update)
        self.assertFalse(service.is_verified)
        self.assertEqual(
            feed.source_notice,
            "Unofficial community data – not verified or endorsed by APSRTC.",
        )
        self.assertEqual(
            RTCFeedImportAttempt.objects.filter(
                provider=RTCFeed.Provider.APSRTC,
                source_type=RTCFeed.SourceType.COMMUNITY,
                status=RTCFeedImportAttempt.Status.SUCCEEDED,
            ).count(),
            2,
        )

    def test_apsrtc_community_import_requires_explicit_rights_and_review_confirmation(self):
            with tempfile.TemporaryDirectory() as directory:
                feed_path = Path(directory) / "community-apsrtc.zip"
                self.make_gtfs_archive(feed_path)
                with self.assertRaises(CommandError):
                    call_command(
                        "import_apsrtc_community_gtfs",
                        feed=str(feed_path),
                        source_url="https://community.example.test/apsrtc-gtfs",
                        source_name="Community transit data contributors",
                        attribution="Attribution required by CC BY 4.0",
                        license_name="CC BY 4.0",
                        license_url="https://creativecommons.org/licenses/by/4.0/",
                        data_as_of="2026-10-31",
                        freshness_note="Reviewed source release date and update history.",
                    )

            self.assertFalse(RTCFeed.objects.exists())
            attempt = RTCFeedImportAttempt.objects.get()
            self.assertEqual(attempt.status, RTCFeedImportAttempt.Status.FAILED)
            self.assertIn("Confirm authorized use", attempt.failure_reason)

    def test_provider_adapters_and_live_vehicle_statuses_do_not_fabricate_gps(self):
        service = RTCService(
            external_trip_id="TRIP1",
            external_route_id="R1",
            external_service_id="SVC1",
        )
        self.assertEqual(integration_for("APSRTC").live_vehicle_status(service)["status"], "LIVE_GPS_UNAVAILABLE")
        self.assertEqual(integration_for("TGSRTC").live_vehicle_status(service)["status"], "LIVE_GPS_UNAVAILABLE")
        self.assertEqual(match_live_vehicle(None, [])["status"], "NOT_SELECTED")
        self.assertEqual(match_live_vehicle(service, None)["status"], "LIVE_GPS_UNAVAILABLE")
        self.assertEqual(match_live_vehicle(service, [])["status"], "VEHICLE_NOT_MATCHED")

        old_update = (timezone.now() - timedelta(minutes=10)).isoformat()
        stale = match_live_vehicle(service, [{
            "trip_id": "TRIP1",
            "recorded_at": old_update,
        }])
        self.assertEqual(stale["status"], "STALE")
        self.assertIsNone(stale["vehicle"])

        current_update = timezone.now().isoformat()
        fresh = match_live_vehicle(service, [{
            "trip_id": "TRIP1",
            "recorded_at": current_update,
            "latitude": 17.0,
            "longitude": 78.0,
        }])
        self.assertEqual(fresh["status"], "FRESH")
        self.assertEqual(fresh["vehicle"]["trip_id"], "TRIP1")

        ambiguous = match_live_vehicle(service, [
            {"trip_id": "TRIP1", "recorded_at": current_update, "latitude": 17.0, "longitude": 78.0},
            {"trip_id": "TRIP1", "recorded_at": current_update, "latitude": 17.1, "longitude": 78.1},
        ])
        self.assertEqual(ambiguous["status"], "VEHICLE_NOT_MATCHED")
        self.assertIsNone(ambiguous["vehicle"])
        invalid_position = match_live_vehicle(service, [{
            "trip_id": "TRIP1",
            "recorded_at": current_update,
            "latitude": 100,
            "longitude": 78,
        }])
        self.assertEqual(invalid_position["status"], "VEHICLE_NOT_MATCHED")
