"""Comprehensive backend, security, protection engine, demo isolation, and E2E API tests."""

from datetime import timedelta
from decimal import Decimal
from django.core.management import call_command
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from apps.accounts.models import AuditLog, User, UserRole
from apps.bookings.models import Booking, PaymentSimulation
from apps.fleet.models import Bus, Operator, VerificationStatus
from apps.geography.models import ApprovalStatus, BusStop, City, District, Route, RouteStop, State
from apps.journeys.models import Journey
from apps.notifications.models import SimulatedCall, SimulatedSMS
from apps.protection.models import ProtectionSession
from apps.support.models import SupportRequest
from apps.tracking.models import VehicleTrackingSession
from apps.tracking.services import ingest_authorized_gps


class BusTripAlertPlatformTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_platform_data")

    def setUp(self):
        self.admin = User.objects.get(email="admin@bustripalert.in")
        self.operator_user = User.objects.get(email="operator@bustripalert.in")
        self.customer1 = User.objects.get(email="customer@bustripalert.in")
        self.customer2 = User.objects.get(email="ravi@bustripalert.in")
        self.demo_user = User.objects.get(email="demo@bustripalert.in")
        self.journey_vja = Journey.objects.get(service_number="BTA-HYD-VJA-101")
        self.journey_tg_rtc = Journey.objects.get(service_number="TGSRTC-SL-4120")

    def auth_as(self, user):
        self.client.force_authenticate(user=user)

    # 1. Authentication & Role Escalation Prevention
    def test_public_registration_enforces_customer_role_only(self):
        resp = self.client.post(
            "/api/auth/register/",
            {
                "full_name": "Test Passenger",
                "phone_number": "+919111111111",
                "email": "newcust@example.com",
                "password": "StrongPassword@123",
                "confirm_password": "StrongPassword@123",
                "preferred_voice_language": "te",
                "role": "ADMIN",  # Attempted privilege escalation must be ignored
            },
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(resp.data["user"]["role"], UserRole.CUSTOMER)
        created = User.objects.get(email="newcust@example.com")
        self.assertEqual(created.role, UserRole.CUSTOMER)

    def test_login_refresh_and_logout_flow(self):
        login = self.client.post(
            "/api/auth/login/",
            {"email": "customer@bustripalert.in", "password": "BusTrip@2026"},
            format="json",
        )
        self.assertEqual(login.status_code, status.HTTP_200_OK)
        access = login.data["access"]
        refresh = login.data["refresh"]

        ref = self.client.post("/api/auth/refresh/", {"refresh": refresh}, format="json")
        self.assertEqual(ref.status_code, status.HTTP_200_OK)
        new_refresh = ref.data["refresh"]

        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
        prof = self.client.get("/api/auth/profile/")
        self.assertEqual(prof.status_code, status.HTTP_200_OK)
        self.assertEqual(prof.data["email"], "customer@bustripalert.in")

        out = self.client.post("/api/auth/logout/", {"refresh": new_refresh}, format="json")
        self.assertEqual(out.status_code, status.HTTP_200_OK)

    # 2. Source / Destination Selection & Search
    def test_source_destination_ordering_and_flexible_search(self):
        mgbs = BusStop.objects.get(code="HYD-MGBS")
        miyapur = BusStop.objects.get(code="HYD-MYP")
        vja = BusStop.objects.get(code="AP-VJA")

        # Valid downstream destinations for MGBS should include VJA, NOT Miyapur (upstream)
        loc_resp = self.client.get(f"/api/journeys/locations/?source_stop_id={mgbs.id}")
        self.assertEqual(loc_resp.status_code, status.HTTP_200_OK)
        dest_ids = {d["id"] for d in loc_resp.data["destinations"]}
        self.assertIn(vja.id, dest_ids)
        self.assertNotIn(miyapur.id, dest_ids)
        self.assertNotIn(mgbs.id, dest_ids)

        # Same source and destination must be rejected
        same_resp = self.client.get(f"/api/journeys/search/?source_stop_id={mgbs.id}&destination_stop_id={mgbs.id}")
        self.assertEqual(same_resp.status_code, status.HTTP_400_BAD_REQUEST)

        # Reverse order (VJA -> MGBS) returns 0 results for HYD->VJA route
        rev_resp = self.client.get(f"/api/journeys/search/?source_stop_id={vja.id}&destination_stop_id={mgbs.id}")
        self.assertEqual(rev_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(rev_resp.data["count"], 0)

        # Valid order (MGBS -> VJA) returns the journey
        ok_resp = self.client.get(f"/api/journeys/search/?source_stop_id={mgbs.id}&destination_stop_id={vja.id}")
        self.assertEqual(ok_resp.status_code, status.HTTP_200_OK)
        self.assertGreaterEqual(ok_resp.data["count"], 1)

        # Spacing-tolerant, case-insensitive registration search ("ts09 ub 4501")
        fuzzy = self.client.get("/api/journeys/search/?q=ts09%20ub%204501")
        self.assertEqual(fuzzy.status_code, status.HTTP_200_OK)
        self.assertGreaterEqual(fuzzy.data["count"], 1)

    # 3. Seat Integrity, Double-Booking Prevention & Ownership Isolation
    def test_seat_hold_double_booking_prevention_and_customer_isolation(self):
        miyapur = BusStop.objects.get(code="HYD-MYP")
        suryapet = BusStop.objects.get(code="TG-SRPT")
        vja = BusStop.objects.get(code="AP-VJA")
        seat1 = self.journey_vja.bus.seats.first()

        # Customer 1 holds & books seat1 for Miyapur -> Suryapet
        self.auth_as(self.customer1)
        hold_resp = self.client.post(
            "/api/seats/hold/",
            {
                "journey_id": self.journey_vja.id,
                "seat_ids": [seat1.id],
                "boarding_stop_id": miyapur.id,
                "destination_stop_id": suryapet.id,
            },
            format="json",
        )
        self.assertEqual(hold_resp.status_code, status.HTTP_201_CREATED)

        book_resp = self.client.post(
            "/api/bookings/",
            {
                "journey_id": self.journey_vja.id,
                "boarding_stop_id": miyapur.id,
                "destination_stop_id": suryapet.id,
                "passengers": [{"seat_id": seat1.id, "passenger_name": "Ananya Rao"}],
                "payment_method": "SIMULATED_UPI",
                "hold_token": hold_resp.data["hold_token"],
            },
            format="json",
        )
        self.assertEqual(book_resp.status_code, status.HTTP_201_CREATED)
        booking_id = book_resp.data["id"]

        # Customer 2 tries to book same seat1 on overlapping segment (Miyapur -> VJA) -> 409 Conflict
        self.auth_as(self.customer2)
        conflict_resp = self.client.post(
            "/api/bookings/",
            {
                "journey_id": self.journey_vja.id,
                "boarding_stop_id": miyapur.id,
                "destination_stop_id": vja.id,
                "passengers": [{"seat_id": seat1.id, "passenger_name": "Ravi Kumar"}],
                "payment_method": "SIMULATED_UPI",
            },
            format="json",
        )
        self.assertEqual(conflict_resp.status_code, status.HTTP_409_CONFLICT)

        # Customer 2 can book same seat1 on NON-overlapping downstream segment (Suryapet -> VJA)
        non_overlap_resp = self.client.post(
            "/api/bookings/",
            {
                "journey_id": self.journey_vja.id,
                "boarding_stop_id": suryapet.id,
                "destination_stop_id": vja.id,
                "passengers": [{"seat_id": seat1.id, "passenger_name": "Ravi Kumar"}],
                "payment_method": "SIMULATED_CARD",
            },
            format="json",
        )
        self.assertEqual(non_overlap_resp.status_code, status.HTTP_201_CREATED)

        # Customer 2 cannot read or cancel Customer 1's booking
        self.assertEqual(self.client.get(f"/api/bookings/{booking_id}/").status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(self.client.post(f"/api/bookings/{booking_id}/cancel/").status_code, status.HTTP_404_NOT_FOUND)

    # 4. Operator Isolation & Custom Pickup Approval Workflow
    def test_operator_role_without_profile_is_provisioned(self):
        operator_user = User.objects.create_user(
            email="orphan-op@bustripalert.in",
            phone_number="+919000000098",
            full_name="Orphan Operator",
            password="StrongPassword@123",
            role=UserRole.OPERATOR,
        )
        self.auth_as(operator_user)

        response = self.client.get("/api/operator/profile/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        operator = Operator.objects.get(owner=operator_user)
        self.assertEqual(response.data["company_name"], operator.company_name)
        self.assertEqual(operator.verification_status, VerificationStatus.PENDING)

    def test_operator_isolation_and_custom_pickup_reapproval(self):
        # Create second operator
        op2_user = User.objects.create_user(
            email="op2@bustripalert.in",
            phone_number="+919000000099",
            full_name="Operator Two",
            password="StrongPassword@123",
            role=UserRole.OPERATOR,
        )
        op2_profile = Operator.objects.get(owner=op2_user)
        op2_profile.company_name = "Op2 Travels"
        op2_profile.verification_status = VerificationStatus.VERIFIED
        op2_profile.save(update_fields=["company_name", "verification_status", "updated_at"])
        op1_bus = self.journey_vja.bus

        self.auth_as(op2_user)
        # Operator 2 cannot view or edit Operator 1's bus
        self.assertEqual(self.client.get(f"/api/operator/buses/{op1_bus.id}/").status_code, status.HTTP_404_NOT_FOUND)

        # Operator 1 requests a custom pickup stop
        self.auth_as(self.operator_user)
        state = State.objects.get(code="TG")
        district = District.objects.filter(state=state).first()
        city = City.objects.filter(district=district).first()
        req_resp = self.client.post(
            "/api/geography/stops/custom-request/",
            {
                "name": "Patancheru Custom Pickup",
                "state": state.id,
                "district": district.id,
                "city": city.id if city else None,
                "latitude": "17.532600",
                "longitude": "78.264400",
            },
            format="json",
        )
        self.assertEqual(req_resp.status_code, status.HTTP_201_CREATED)
        stop_id = req_resp.data["bus_stop"]["id"]
        approval_id = req_resp.data["approval"]["id"]

        # Customer search locations must NOT include pending stop yet
        pub_stops = self.client.get("/api/geography/stops/")
        self.assertFalse(any(s["id"] == stop_id for s in pub_stops.data))

        # Admin approves custom pickup
        self.auth_as(self.admin)
        rev_resp = self.client.post(
            f"/api/admin/geography/approvals/{approval_id}/review/",
            {"decision": "APPROVED"},
            format="json",
        )
        self.assertEqual(rev_resp.status_code, status.HTTP_200_OK)
        self.assertTrue(BusStop.objects.get(id=stop_id).is_active)

        # Coordinate change requires re-approval and deactivates stop in the meantime
        self.auth_as(self.operator_user)
        coord_resp = self.client.patch(
            f"/api/geography/stops/{stop_id}/request-coordinate-change/",
            {"latitude": "17.533100", "longitude": "78.265000"},
            format="json",
        )
        self.assertEqual(coord_resp.status_code, status.HTTP_200_OK)
        stop_obj = BusStop.objects.get(id=stop_id)
        self.assertEqual(stop_obj.approval_status, ApprovalStatus.PENDING)
        self.assertFalse(stop_obj.is_active)

    # 5. Journey Protection Engine & Stale GPS Guard
    def test_boarding_and_destination_protection_idempotency_and_stale_guard(self):
        # Book on HYD-VJA journey boarding at LB Nagar (#5) and dropping at Kodad (#7)
        lbn = BusStop.objects.get(code="HYD-LBN")
        kdd = BusStop.objects.get(code="TG-KDD")
        seat = self.journey_vja.bus.seats.last()

        self.auth_as(self.customer1)
        book = self.client.post(
            "/api/bookings/",
            {
                "journey_id": self.journey_vja.id,
                "boarding_stop_id": lbn.id,
                "destination_stop_id": kdd.id,
                "passengers": [{"seat_id": seat.id, "passenger_name": "Ananya Rao"}],
            },
            format="json",
        )
        self.assertEqual(book.status_code, status.HTTP_201_CREATED)
        ps = ProtectionSession.objects.get(booking_id=book.data["id"])

        # Simulate bus arriving at stop #1 (Miyapur = 4 stops before LB Nagar -> B_MINUS_4)
        myp = BusStop.objects.get(code="HYD-MYP")
        ingest_authorized_gps(self.journey_vja, float(myp.latitude), float(myp.longitude), is_demo=False)
        ps.refresh_from_db()
        self.assertEqual(ps.boarding_calls_sent, 1)
        self.assertEqual(ps.boarding_sms_sent, 1)

        # Ingest same stop again -> Idempotent! Must NOT send duplicate alerts
        ingest_authorized_gps(self.journey_vja, float(myp.latitude), float(myp.longitude), is_demo=False)
        ps.refresh_from_db()
        self.assertEqual(ps.boarding_calls_sent, 1)
        self.assertEqual(ps.boarding_sms_sent, 1)

        # Passenger responds I AM COMING -> controlled grace note, never promises bus will wait
        resp_coming = self.client.post(
            "/api/protection/responses/",
            {"protection_session_id": ps.id, "action": "I_AM_COMING"},
            format="json",
        )
        self.assertEqual(resp_coming.status_code, status.HTTP_201_CREATED)
        self.assertIn("cannot promise", resp_coming.data["response"]["system_note"].lower())

        # Passenger confirms I AM IN THE BUS -> stops boarding alerts
        resp_board = self.client.post(
            "/api/protection/responses/",
            {"protection_session_id": ps.id, "action": "I_AM_IN_THE_BUS"},
            format="json",
        )
        self.assertEqual(resp_board.status_code, status.HTTP_201_CREATED)
        ps.refresh_from_db()
        self.assertEqual(ps.boarding_status, ProtectionSession.BoardingStatus.BOARDED)

        # Stale GPS guard: mark tracking stale near destination -> must NOT fire production destination alerts
        ts = VehicleTrackingSession.objects.get(journey=self.journey_vja)
        ts.current_stop_order = 6
        ts.current_latitude = Decimal(str(float(kdd.latitude) + 0.01))
        ts.current_longitude = Decimal(str(float(kdd.longitude)))
        ts.last_gps_at = timezone.now() - timedelta(minutes=30)
        ts.is_demo = False
        ts.save()
        from apps.protection.services import evaluate_journey_protection

        evaluate_journey_protection(self.journey_vja)
        ps.refresh_from_db()
        self.assertEqual(ps.destination_calls_sent, 0)

        # Live GPS within 2km of Kodad fires destination alert
        ingest_authorized_gps(
            self.journey_vja,
            float(kdd.latitude) + 0.008,  # ~0.9 km away, closer to Suryapet/Kodad check
            float(kdd.longitude),
            is_demo=False,
        )
        # Snap directly to Kodad arrival
        ingest_authorized_gps(self.journey_vja, float(kdd.latitude), float(kdd.longitude), is_demo=False)
        ps.refresh_from_db()
        self.assertEqual(ps.destination_status, ProtectionSession.DestinationStatus.COMPLETED)

    # 6. RTC Reference Compliance
    def test_rtc_reference_is_non_bookable_and_isolated(self):
        self.auth_as(self.customer1)
        rtc_status = self.client.get("/api/rtc/status/")
        self.assertEqual(rtc_status.status_code, status.HTTP_200_OK)
        self.assertFalse(rtc_status.data["providers"]["APSRTC"]["official_public_api_verified"])

        # Seat layout on RTC reference returns non-bookable notice
        seat_resp = self.client.get(f"/api/journeys/{self.journey_tg_rtc.id}/seats/")
        self.assertEqual(seat_resp.status_code, status.HTTP_200_OK)
        self.assertFalse(seat_resp.data["is_bookable"])
        self.assertEqual(seat_resp.data["seats"], [])

    # 7. Internal Demo Access Isolation, Shared Sync, Privacy & Early End Semantics
    def test_internal_demo_isolation_shared_movement_and_early_end(self):
        # Customer/Operator/Admin cannot access internal demo endpoints
        for non_demo in (self.customer1, self.operator_user, self.admin):
            self.auth_as(non_demo)
            self.assertEqual(self.client.get("/api/internal/demo/setup-options/").status_code, status.HTTP_403_FORBIDDEN)

        # Two customers book different destinations on the same WGL journey
        j_wgl = Journey.objects.get(service_number="BTA-HYD-WGL-202")
        mgbs = BusStop.objects.get(code="HYD-MGBS")
        jbs = BusStop.objects.get(code="HYD-JBS")
        uppal = BusStop.objects.get(code="HYD-UPL")
        wgl = BusStop.objects.get(code="TG-WGL")
        seats = list(j_wgl.bus.seats.all()[:2])

        self.auth_as(self.customer1)
        b1 = self.client.post(
            "/api/bookings/",
            {
                "journey_id": j_wgl.id,
                "boarding_stop_id": mgbs.id,
                "destination_stop_id": uppal.id,  # Drops early at Uppal (#3)
                "passengers": [{"seat_id": seats[0].id, "passenger_name": "Ananya Rao"}],
            },
            format="json",
        )
        self.assertEqual(b1.status_code, status.HTTP_201_CREATED)

        self.auth_as(self.customer2)
        b2 = self.client.post(
            "/api/bookings/",
            {
                "journey_id": j_wgl.id,
                "boarding_stop_id": jbs.id,
                "destination_stop_id": wgl.id,  # Drops at terminal Warangal (#4)
                "passengers": [{"seat_id": seats[1].id, "passenger_name": "Ravi Kumar"}],
            },
            format="json",
        )
        self.assertEqual(b2.status_code, status.HTTP_201_CREATED)

        # Demo user configures and starts WGL journey
        self.auth_as(self.demo_user)
        cfg = self.client.post(
            "/api/internal/demo/sessions/",
            {"journey_id": j_wgl.id, "boarding_stop_id": mgbs.id, "destination_stop_id": uppal.id, "create_demo_booking": False},
            format="json",
        )
        self.assertEqual(cfg.status_code, status.HTTP_201_CREATED)
        demo_id = cfg.data["id"]

        # Verify Demo payload contains ZERO customer PII
        raw_json = str(cfg.data)
        self.assertNotIn("customer@bustripalert.in", raw_json)
        self.assertNotIn("Ananya Rao", raw_json)
        self.assertNotIn("Ravi Kumar", raw_json)

        # Start bus (#1 MGBS) -> Next Stop (#2 JBS) -> Next Stop (#3 Uppal)
        self.client.post(f"/api/internal/demo/sessions/{demo_id}/control/", {"action": "START"}, format="json")
        self.client.post(f"/api/internal/demo/sessions/{demo_id}/control/", {"action": "NEXT_STOP"}, format="json")
        self.client.post(f"/api/internal/demo/sessions/{demo_id}/control/", {"action": "NEXT_STOP"}, format="json")

        # Customer 1 (destination Uppal #3) MUST now be COMPLETED, while Customer 2 (destination WGL #4) is NOT completed!
        booking1 = Booking.objects.get(id=b1.data["id"])
        booking2 = Booking.objects.get(id=b2.data["id"])
        self.assertEqual(booking1.status, Booking.Status.COMPLETED)
        self.assertNotEqual(booking2.status, Booking.Status.COMPLETED)

        # End demo early -> Customer 2 MUST NOT be falsely marked COMPLETED!
        end_resp = self.client.post(f"/api/internal/demo/sessions/{demo_id}/control/", {"action": "END"}, format="json")
        self.assertEqual(end_resp.status_code, status.HTTP_200_OK)
        booking2.refresh_from_db()
        self.assertNotEqual(booking2.status, Booking.Status.COMPLETED)

    def test_missed_bus_support_and_admin_verification_audit_logs(self):
        # Customer creates booking, triggers I_MISSED_THE_BUS -> creates support ticket, does NOT cancel booking
        j_rgia = Journey.objects.get(service_number="BTA-HYD-RGIA-303")
        jbs = BusStop.objects.get(code="HYD-JBS")
        rgia = BusStop.objects.get(code="HYD-RGIA")
        seat = j_rgia.bus.seats.first()

        self.auth_as(self.customer1)
        b_resp = self.client.post(
            "/api/bookings/",
            {
                "journey_id": j_rgia.id,
                "boarding_stop_id": jbs.id,
                "destination_stop_id": rgia.id,
                "passengers": [{"seat_id": seat.id, "passenger_name": "Ananya Rao"}],
            },
            format="json",
        )
        self.assertEqual(b_resp.status_code, status.HTTP_201_CREATED)
        ps = ProtectionSession.objects.get(booking_id=b_resp.data["id"])

        missed_resp = self.client.post(
            "/api/protection/responses/",
            {"protection_session_id": ps.id, "action": "I_MISSED_THE_BUS"},
            format="json",
        )
        self.assertEqual(missed_resp.status_code, status.HTTP_201_CREATED)
        booking = Booking.objects.get(id=b_resp.data["id"])
        self.assertEqual(booking.status, Booking.Status.ASSISTANCE_REQUESTED)
        self.assertTrue(SupportRequest.objects.filter(booking=booking, is_demo=False).exists())

        # Bus reaching destination after MISSED_ASSISTANCE must NOT send destination alerts or complete protection
        ingest_authorized_gps(j_rgia, float(rgia.latitude), float(rgia.longitude), is_demo=False)
        ps.refresh_from_db()
        self.assertEqual(ps.destination_calls_sent, 0)
        self.assertNotEqual(ps.destination_status, ProtectionSession.DestinationStatus.COMPLETED)

        # Operator adds a 2+1 bus; duplicate seat numbers must fail; valid bus creates 15 seats; Admin verifies & logs audit
        self.auth_as(self.operator_user)
        bad_bus = self.client.post(
            "/api/operator/buses/",
            {
                "bus_name": "Bad Duplicate Bus",
                "bus_number": "DUP999",
                "registration_number": "TS09ZZ9999",
                "seat_layout_type": "2+1",
                "total_seats": 4,
                "custom_seat_numbers": ["1A", "1A", "1B", "2A"],
            },
            format="json",
        )
        self.assertEqual(bad_bus.status_code, status.HTTP_400_BAD_REQUEST)

        good_bus = self.client.post(
            "/api/operator/buses/",
            {
                "bus_name": "Telangana 2+1 Coach",
                "bus_number": "BTA909",
                "registration_number": "TS09UA9090",
                "seat_layout_type": "2+1",
                "total_seats": 15,
            },
            format="json",
        )
        self.assertEqual(good_bus.status_code, status.HTTP_201_CREATED)
        self.assertEqual(len(good_bus.data["seats"]), 15)

        self.auth_as(self.admin)
        ver_resp = self.client.post(
            f"/api/admin/buses/{good_bus.data['id']}/verify/",
            {"verification_status": "VERIFIED"},
            format="json",
        )
        self.assertEqual(ver_resp.status_code, status.HTTP_200_OK)
        self.assertTrue(AuditLog.objects.filter(action="ADMIN_BUS_VERIFIED", target_id=str(good_bus.data["id"])).exists())

    def test_source_destination_invalid_and_intermediate_stops(self):
        # Non-numeric and unknown stop IDs must return 400 cleanly
        self.assertEqual(self.client.get("/api/journeys/locations/?source_stop_id=abc").status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(self.client.get("/api/journeys/locations/?source_stop_id=999999").status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(self.client.get("/api/journeys/search/?source_stop_id=abc").status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(self.client.get("/api/journeys/search/?source_stop_id=999999").status_code, status.HTTP_400_BAD_REQUEST)

        # Intermediate stops (KPHB -> Suryapet) return matching journey & segment fare
        kphb = BusStop.objects.get(code="HYD-KPHB")
        suryapet = BusStop.objects.get(code="TG-SRPT")
        res = self.client.get(f"/api/journeys/search/?source_stop_id={kphb.id}&destination_stop_id={suryapet.id}")
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertGreaterEqual(res.data["count"], 1)
        self.assertLess(res.data["results"][0]["segment_fare"], float(res.data["results"][0]["base_fare"]))

        # Empty search results for distant future date
        empty_res = self.client.get("/api/journeys/search/?date=2099-01-01")
        self.assertEqual(empty_res.status_code, status.HTTP_200_OK)
        self.assertEqual(empty_res.data["count"], 0)

    def test_seat_hold_expiration_and_segment_mismatch_rejected(self):
        from apps.bookings.models import SeatHold

        miyapur = BusStop.objects.get(code="HYD-MYP")
        mgbs = BusStop.objects.get(code="HYD-MGBS")
        vja = BusStop.objects.get(code="AP-VJA")
        seat = self.journey_vja.bus.seats.all()[3]

        self.auth_as(self.customer1)
        # Missing journey returns 400 cleanly
        bad_hold = self.client.post(
            "/api/seats/hold/",
            {"journey_id": 999999, "seat_ids": [seat.id], "boarding_stop_id": miyapur.id, "destination_stop_id": mgbs.id},
            format="json",
        )
        self.assertEqual(bad_hold.status_code, status.HTTP_400_BAD_REQUEST)

        # Hold for Miyapur -> MGBS
        hold = self.client.post(
            "/api/seats/hold/",
            {"journey_id": self.journey_vja.id, "seat_ids": [seat.id], "boarding_stop_id": miyapur.id, "destination_stop_id": mgbs.id},
            format="json",
        )
        self.assertEqual(hold.status_code, status.HTTP_201_CREATED)
        token = hold.data["hold_token"]

        # Mismatched segment (Miyapur -> VJA) with that hold_token must be rejected (409)
        mismatch = self.client.post(
            "/api/bookings/",
            {
                "journey_id": self.journey_vja.id,
                "boarding_stop_id": miyapur.id,
                "destination_stop_id": vja.id,
                "passengers": [{"seat_id": seat.id, "passenger_name": "Ananya Rao"}],
                "hold_token": token,
            },
            format="json",
        )
        self.assertEqual(mismatch.status_code, status.HTTP_409_CONFLICT)

        # Expire hold in DB -> Customer 1 hold fails, Customer 2 can book seat
        SeatHold.objects.filter(hold_token=token).update(expires_at=timezone.now() - timedelta(minutes=1))
        expired_try = self.client.post(
            "/api/bookings/",
            {
                "journey_id": self.journey_vja.id,
                "boarding_stop_id": miyapur.id,
                "destination_stop_id": mgbs.id,
                "passengers": [{"seat_id": seat.id, "passenger_name": "Ananya Rao"}],
                "hold_token": token,
            },
            format="json",
        )
        self.assertEqual(expired_try.status_code, status.HTTP_409_CONFLICT)

        self.auth_as(self.customer2)
        c2_ok = self.client.post(
            "/api/bookings/",
            {
                "journey_id": self.journey_vja.id,
                "boarding_stop_id": miyapur.id,
                "destination_stop_id": mgbs.id,
                "passengers": [{"seat_id": seat.id, "passenger_name": "Ravi Kumar"}],
            },
            format="json",
        )
        self.assertEqual(c2_ok.status_code, status.HTTP_201_CREATED)

    def test_operator_journey_edit_and_demo_protects_live_production_gps(self):
        self.auth_as(self.operator_user)
        new_dep = (timezone.now() + timedelta(hours=5)).isoformat()
        bad_arr = (timezone.now() + timedelta(hours=4)).isoformat()
        good_arr = (timezone.now() + timedelta(hours=10)).isoformat()

        bad_edit = self.client.patch(
            f"/api/operator/journeys/{self.journey_vja.id}/",
            {"departure_datetime": new_dep, "arrival_datetime": bad_arr},
            format="json",
        )
        self.assertEqual(bad_edit.status_code, status.HTTP_400_BAD_REQUEST)

        good_edit = self.client.patch(
            f"/api/operator/journeys/{self.journey_vja.id}/",
            {"departure_datetime": new_dep, "arrival_datetime": good_arr, "base_fare": 700},
            format="json",
        )
        self.assertEqual(good_edit.status_code, status.HTTP_200_OK)

        # Ingest live production Operator GPS -> Demo must refuse to override active live GPS
        myp = BusStop.objects.get(code="HYD-MYP")
        ingest_authorized_gps(self.journey_vja, float(myp.latitude), float(myp.longitude), is_demo=False)
        self.auth_as(self.demo_user)
        demo_try = self.client.post(
            "/api/internal/demo/sessions/",
            {"journey_id": self.journey_vja.id, "create_demo_booking": False},
            format="json",
        )
        self.assertEqual(demo_try.status_code, status.HTTP_400_BAD_REQUEST)

    def test_operator_creation_missing_profile_pending_verified_and_isolation(self):
        # 1. Admin creates a brand-new pending operator transactionally
        self.auth_as(self.admin)
        create_op = self.client.post(
            "/api/admin/operators/",
            {
                "full_name": "Kiran Reddy",
                "company_name": "Kiran Highway Travels",
                "email": "kiran.op@bustripalert.in",
                "phone_number": "+919000000777",
                "license_number": "TG-OP-777",
                "password": "StrongOpPassword@123",
                "auto_verify": False,
            },
            format="json",
        )
        self.assertEqual(create_op.status_code, status.HTTP_201_CREATED)
        self.assertEqual(create_op.data["verification_status"], VerificationStatus.PENDING)

        # Duplicate company or email must be rejected cleanly
        dup_op = self.client.post(
            "/api/admin/operators/",
            {
                "full_name": "Duplicate",
                "company_name": "Kiran Highway Travels",
                "email": "kiran.op2@bustripalert.in",
                "phone_number": "+919000000778",
                "password": "StrongOpPassword@123",
            },
            format="json",
        )
        self.assertEqual(dup_op.status_code, status.HTTP_400_BAD_REQUEST)

        # 2. Newly created pending operator logs in via JWT and loads dashboard endpoints cleanly (NO 404!)
        self.client.force_authenticate(user=None)
        login = self.client.post(
            "/api/auth/login/",
            {"email": "kiran.op@bustripalert.in", "password": "StrongOpPassword@123"},
            format="json",
        )
        self.assertEqual(login.status_code, status.HTTP_200_OK)
        self.assertEqual(login.data["user"]["operator_verification_status"], VerificationStatus.PENDING)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {login.data['access']}")

        prof = self.client.get("/api/operator/profile/")
        self.assertEqual(prof.status_code, status.HTTP_200_OK)
        self.assertEqual(prof.data["verification_status"], VerificationStatus.PENDING)
        self.assertEqual(self.client.get("/api/operator/buses/").status_code, status.HTTP_200_OK)
        self.assertEqual(self.client.get("/api/operator/journeys/").status_code, status.HTTP_200_OK)
        self.assertEqual(self.client.get("/api/operator/bookings/").status_code, status.HTTP_200_OK)

        # 3. Legacy/broken operator user whose Operator record was deleted recovers safely via ensure_operator_for_user
        self.client.credentials()
        self.client.force_authenticate(user=None)
        op_id = prof.data["id"]
        Operator.objects.filter(id=op_id).delete()
        new_op_user = User.objects.get(email="kiran.op@bustripalert.in")
        self.auth_as(new_op_user)
        recovered = self.client.get("/api/operator/profile/")
        self.assertEqual(recovered.status_code, status.HTTP_200_OK)
        self.assertEqual(recovered.data["verification_status"], VerificationStatus.PENDING)

        # 4. Customer accessing /api/operator/profile/ gets 403 Forbidden (not 404/500)
        self.auth_as(self.customer1)
        self.assertEqual(self.client.get("/api/operator/profile/").status_code, status.HTTP_403_FORBIDDEN)

        # 5. Admin verifies operator -> status becomes VERIFIED
        self.auth_as(self.admin)
        ver = self.client.post(
            f"/api/admin/operators/{recovered.data['id']}/verify/",
            {"verification_status": VerificationStatus.VERIFIED},
            format="json",
        )
        self.assertEqual(ver.status_code, status.HTTP_200_OK)
        self.assertEqual(ver.data["verification_status"], VerificationStatus.VERIFIED)

    def test_geography_hierarchy_apis_spacing_tolerant_search_and_seed_idempotency(self):
        # Verify hierarchy & search endpoints
        self.assertEqual(self.client.get("/api/geography/states/").status_code, status.HTTP_200_OK)
        self.assertEqual(self.client.get("/api/geography/districts/").status_code, status.HTTP_200_OK)
        self.assertEqual(self.client.get("/api/geography/cities/").status_code, status.HTTP_200_OK)
        self.assertEqual(self.client.get("/api/geography/mandals/").status_code, status.HTTP_200_OK)
        self.assertEqual(self.client.get("/api/geography/localities/").status_code, status.HTTP_200_OK)
        self.assertEqual(self.client.get("/api/geography/sources/").status_code, status.HTTP_200_OK)

        # Spacing-tolerant and alias search ("lbnagar" -> LB Nagar, "imlibun" -> MGBS)
        lb_res = self.client.get("/api/geography/search/?q=lbnagar")
        self.assertEqual(lb_res.status_code, status.HTTP_200_OK)
        lb_codes = [s["code"] for s in lb_res.data["results"]]
        self.assertIn("HYD-LBN", lb_codes)

        mgbs_res = self.client.get("/api/geography/stops/?q=imlibun")
        self.assertEqual(mgbs_res.status_code, status.HTTP_200_OK)
        self.assertIn("HYD-MGBS", [s["code"] for s in mgbs_res.data])

        # Route stops endpoint
        route = Route.objects.get(code="HYD-VJA-NH65")
        route_search = self.client.get("/api/geography/routes/?q=hyd-vja")
        self.assertEqual(route_search.status_code, status.HTTP_200_OK)
        self.assertIn(route.id, [item["id"] for item in route_search.data])

        destination_search = self.client.get("/api/geography/routes/?q=vijayawada")
        self.assertIn(route.id, [item["id"] for item in destination_search.data])
        route_data = next(item for item in destination_search.data if item["id"] == route.id)
        self.assertEqual(route_data["geometry_status"], Route.GeometryStatus.UNVERIFIED)
        self.assertEqual(route_data["origin_state_name"], "Telangana")
        self.assertEqual(route_data["destination_state_name"], "Andhra Pradesh")

        route_detail = self.client.get(f"/api/geography/routes/{route.id}/")
        self.assertEqual(route_detail.status_code, status.HTTP_200_OK)
        self.assertEqual(route_detail.data["code"], route.code)

        r_stops = self.client.get(f"/api/geography/routes/{route.id}/stops/")
        self.assertEqual(r_stops.status_code, status.HTTP_200_OK)
        self.assertGreaterEqual(len(r_stops.data), 8)
        self.assertEqual([stop["stop_order"] for stop in r_stops.data], list(range(1, len(r_stops.data) + 1)))
        self.assertTrue(all(stop["latitude"] and stop["longitude"] for stop in r_stops.data))
        self.assertEqual(r_stops.data[0]["stop_code"], "HYD-MYP")
        self.assertEqual(r_stops.data[-1]["stop_code"], "AP-VJA")

        route.is_active = False
        route.save(update_fields=["is_active", "updated_at"])
        self.assertNotIn(route.id, [item["id"] for item in self.client.get("/api/geography/routes/").data])
        self.assertEqual(
            self.client.get(f"/api/geography/routes/{route.id}/").status_code,
            status.HTTP_404_NOT_FOUND,
        )
        route.is_active = True
        route.save(update_fields=["is_active", "updated_at"])

        # Seed preserves manually approved admin changes and validates cleanly
        mgbs = BusStop.objects.get(code="HYD-MGBS")
        mgbs.approved_by = self.admin
        mgbs.name = "MGBS Admin Verified Name"
        mgbs.save()
        route_count_before = Route.objects.count()
        route_stop_count_before = RouteStop.objects.count()
        call_command("seed_geography")
        self.assertEqual(Route.objects.count(), route_count_before)
        self.assertEqual(RouteStop.objects.count(), route_stop_count_before)
        mgbs.refresh_from_db()
        self.assertEqual(mgbs.name, "MGBS Admin Verified Name")
        call_command("validate_geography")
