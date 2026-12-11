"""Idempotent development & verification data seeder for BusTripAlert."""

from datetime import timedelta
from decimal import Decimal
import os
from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import AdminProfile, CustomerProfile, User, UserPreferences, UserRole, VoiceLanguage
from apps.fleet.models import Bus, BusType, Operator, VerificationStatus
from apps.geography.models import Route
from apps.journeys.models import Journey, JourneyProviderReference, JourneyStop
from apps.tracking.models import VehicleTrackingSession


class Command(BaseCommand):
    help = "Seed verified geography, bus types, sample operators, journeys, and role accounts for local testing."

    @transaction.atomic
    def handle(self, *args, **options):
        call_command("seed_verified_geography")

        dev_password = os.getenv("DEV_SEED_PASSWORD", "BusTrip@2026")

        # 1. Seed Role Accounts
        admin_user, created = User.objects.get_or_create(
            email="admin@bustripalert.in",
            defaults={
                "phone_number": "+919000000001",
                "full_name": "Platform Admin",
                "role": UserRole.ADMIN,
                "is_staff": True,
                "is_superuser": True,
                "is_verified": True,
                "preferred_voice_language": VoiceLanguage.ENGLISH,
            },
        )
        if created:
            admin_user.set_password(dev_password)
            admin_user.save()
        AdminProfile.objects.get_or_create(user=admin_user, defaults={"employee_code": "BTA-ADM-01"})
        UserPreferences.objects.get_or_create(user=admin_user)

        op_user, created = User.objects.get_or_create(
            email="operator@bustripalert.in",
            defaults={
                "phone_number": "+919000000002",
                "full_name": "Telangana Express Operator",
                "role": UserRole.OPERATOR,
                "is_verified": True,
                "preferred_voice_language": VoiceLanguage.TELUGU,
            },
        )
        if created:
            op_user.set_password(dev_password)
            op_user.save()
        UserPreferences.objects.get_or_create(user=op_user)

        cust_user, created = User.objects.get_or_create(
            email="customer@bustripalert.in",
            defaults={
                "phone_number": "+919000000003",
                "full_name": "Ananya Rao",
                "role": UserRole.CUSTOMER,
                "is_verified": True,
                "preferred_voice_language": VoiceLanguage.ENGLISH,
            },
        )
        if created:
            cust_user.set_password(dev_password)
            cust_user.save()
        CustomerProfile.objects.get_or_create(user=cust_user, defaults={"default_city_name": "Hyderabad"})
        UserPreferences.objects.get_or_create(user=cust_user)

        cust2_user, created = User.objects.get_or_create(
            email="ravi@bustripalert.in",
            defaults={
                "phone_number": "+919000000005",
                "full_name": "Ravi Kumar",
                "role": UserRole.CUSTOMER,
                "is_verified": True,
                "preferred_voice_language": VoiceLanguage.TELUGU,
            },
        )
        if created:
            cust2_user.set_password(dev_password)
            cust2_user.save()
        CustomerProfile.objects.get_or_create(user=cust2_user, defaults={"default_city_name": "Hyderabad"})
        UserPreferences.objects.get_or_create(user=cust2_user)

        demo_user, created = User.objects.get_or_create(
            email="demo@bustripalert.in",
            defaults={
                "phone_number": "+919000000004",
                "full_name": "Internal Demo Controller",
                "role": UserRole.DEMO,
                "is_verified": True,
                "preferred_voice_language": VoiceLanguage.ENGLISH,
            },
        )
        if created:
            demo_user.set_password(dev_password)
            demo_user.save()
        UserPreferences.objects.get_or_create(user=demo_user)

        # 2. Bus Types
        bt_22, _ = BusType.objects.get_or_create(
            name="AC Luxury Seater (2+2)",
            defaults={"seat_layout_type": "2+2", "has_ac": True, "has_sleeper": False, "description": "Standard 2+2 highway coach"},
        )
        bt_21, _ = BusType.objects.get_or_create(
            name="Executive Semi-Sleeper (2+1)",
            defaults={"seat_layout_type": "2+1", "has_ac": True, "has_sleeper": True, "description": "Spacious 2+1 executive coach"},
        )

        # 3. Verified Private Operator + RTC Reference Operators
        priv_op, _ = Operator.objects.update_or_create(
            owner=op_user,
            defaults={
                "company_name": "Deccan Shield Travels",
                "operator_type": Operator.OperatorType.PRIVATE,
                "license_number": "TG-OP-2026-881",
                "contact_phone": "+919000000002",
                "contact_email": "operator@bustripalert.in",
                "verification_status": VerificationStatus.VERIFIED,
                "verified_by": admin_user,
                "verified_at": timezone.now(),
            },
        )
        tgsrtc_op, _ = Operator.objects.get_or_create(
            company_name="TGSRTC (Public Open-Data Reference)",
            defaults={
                "operator_type": Operator.OperatorType.TGSRTC_REF,
                "verification_status": VerificationStatus.VERIFIED,
                "verified_by": admin_user,
                "verified_at": timezone.now(),
            },
        )
        apsrtc_op, _ = Operator.objects.get_or_create(
            company_name="APSRTC (Schedule Reference)",
            defaults={
                "operator_type": Operator.OperatorType.APSRTC_REF,
                "verification_status": VerificationStatus.VERIFIED,
                "verified_by": admin_user,
                "verified_at": timezone.now(),
            },
        )

        # 4. Buses
        bus1, b1_created = Bus.objects.get_or_create(
            bus_number="BTA101",
            defaults={
                "operator": priv_op,
                "bus_type": bt_22,
                "bus_name": "Deccan Express AC",
                "registration_number": "TS09UB4501",
                "seat_layout_type": "2+2",
                "total_seats": 32,
                "amenities": ["AC", "GPS Protection", "Charging Port", "Reading Light"],
                "verification_status": VerificationStatus.VERIFIED,
                "verified_by": admin_user,
                "verified_at": timezone.now(),
                "is_active": True,
            },
        )
        if b1_created or bus1.seats.count() == 0:
            bus1.generate_seats()

        bus2, b2_created = Bus.objects.get_or_create(
            bus_number="BTA202",
            defaults={
                "operator": priv_op,
                "bus_type": bt_21,
                "bus_name": "Kakatiya Executive 2+1",
                "registration_number": "TS09UC7712",
                "seat_layout_type": "2+1",
                "total_seats": 24,
                "amenities": ["AC", "2+1 Recliner", "GPS Protection", "Water Bottle"],
                "verification_status": VerificationStatus.VERIFIED,
                "verified_by": admin_user,
                "verified_at": timezone.now(),
                "is_active": True,
            },
        )
        if b2_created or bus2.seats.count() == 0:
            bus2.generate_seats()

        bus3, b3_created = Bus.objects.get_or_create(
            bus_number="BTA303",
            defaults={
                "operator": priv_op,
                "bus_type": bt_22,
                "bus_name": "Airport Flyer Express",
                "registration_number": "TS08PA1109",
                "seat_layout_type": "2+2",
                "total_seats": 28,
                "amenities": ["AC", "Luggage Bay", "GPS Protection"],
                "verification_status": VerificationStatus.VERIFIED,
                "verified_by": admin_user,
                "verified_at": timezone.now(),
                "is_active": True,
            },
        )
        if b3_created or bus3.seats.count() == 0:
            bus3.generate_seats()

        rtc_bus_tg, _ = Bus.objects.get_or_create(
            bus_number="TGSRTC-REF-WGL",
            defaults={
                "operator": tgsrtc_op,
                "bus_type": bt_22,
                "bus_name": "TGSRTC Super Luxury (Reference)",
                "registration_number": "TGSRTC-REF-01",
                "seat_layout_type": "2+2",
                "total_seats": 36,
                "verification_status": VerificationStatus.VERIFIED,
                "is_active": True,
            },
        )
        rtc_bus_ap, _ = Bus.objects.get_or_create(
            bus_number="APSRTC-REF-VJA",
            defaults={
                "operator": apsrtc_op,
                "bus_type": bt_22,
                "bus_name": "APSRTC Garuda Plus (Reference)",
                "registration_number": "APSRTC-REF-01",
                "seat_layout_type": "2+2",
                "total_seats": 40,
                "verification_status": VerificationStatus.VERIFIED,
                "is_active": True,
            },
        )

        # 5. Journeys (Today + Tomorrow)
        now = timezone.now()
        today = timezone.localdate()
        route_vja = Route.objects.get(code="HYD-VJA-NH65")
        route_wgl = Route.objects.get(code="HYD-WGL-NH163")
        route_rgia = Route.objects.get(code="HYD-RGIA-EXP")

        def ensure_journey(service_no, bus, operator, route, dep_offset_hrs, dur_hrs, fare, provider, rtc_code="", bookable=True):
            dep = now + timedelta(hours=dep_offset_hrs)
            arr = dep + timedelta(hours=dur_hrs)
            j, j_created = Journey.objects.get_or_create(
                service_number=service_no,
                journey_date=dep.date(),
                defaults={
                    "operator": operator,
                    "bus": bus,
                    "route": route,
                    "journey_name": f"{bus.bus_name} ({route.origin_stop.name} → {route.destination_stop.name})",
                    "departure_datetime": dep,
                    "arrival_datetime": arr,
                    "base_fare": Decimal(str(fare)),
                    "status": Journey.Status.SCHEDULED,
                    "eligibility_status": Journey.EligibilityStatus.ELIGIBLE,
                    "is_bookable": bookable,
                    "source_provider": provider,
                    "rtc_reference_code": rtc_code,
                    "is_demo_eligible": bookable,
                    "created_by": op_user if bookable else admin_user,
                },
            )
            r_stops = list(route.stops.select_related("bus_stop").order_by("stop_order"))
            seeded_route_stop_ids = [rs.bus_stop_id for rs in r_stops]
            existing_route_stop_ids = list(j.stops.order_by("stop_order").values_list("bus_stop_id", flat=True))
            if j_created or existing_route_stop_ids != seeded_route_stop_ids:
                j.stops.all().delete()
                total_secs = (arr - dep).total_seconds()
                max_dist = float(r_stops[-1].distance_from_origin_km) or 1.0
                for rs in r_stops:
                    ratio = float(rs.distance_from_origin_km) / max_dist
                    stop_dt = dep + timedelta(seconds=int(total_secs * ratio))
                    JourneyStop.objects.create(
                        journey=j,
                        bus_stop=rs.bus_stop,
                        stop_order=rs.stop_order,
                        scheduled_arrival=stop_dt,
                        scheduled_departure=stop_dt,
                        distance_from_origin_km=rs.distance_from_origin_km,
                        fare_from_origin=round(fare * ratio, 2) if bookable else Decimal("0.00"),
                        is_boarding_point=rs.is_boarding_allowed,
                        is_dropping_point=rs.is_dropping_allowed,
                    )
                VehicleTrackingSession.objects.get_or_create(
                    journey=j,
                    defaults={
                        "source_type": VehicleTrackingSession.SourceType.UNAVAILABLE,
                        "tracking_status": VehicleTrackingSession.TrackingStatus.UNAVAILABLE,
                    },
                )
            return j

        ensure_journey("BTA-HYD-VJA-101", bus1, priv_op, route_vja, 2, 6, 650, Journey.SourceProvider.PRIVATE_OPERATOR)
        ensure_journey("BTA-HYD-WGL-202", bus2, priv_op, route_wgl, 1, 3.5, 420, Journey.SourceProvider.PRIVATE_OPERATOR)
        ensure_journey("BTA-HYD-RGIA-303", bus3, priv_op, route_rgia, 1, 1.5, 250, Journey.SourceProvider.PRIVATE_OPERATOR)
        ensure_journey("BTA-HYD-VJA-102", bus1, priv_op, route_vja, 26, 6, 650, Journey.SourceProvider.PRIVATE_OPERATOR)

        j_tg = ensure_journey(
            "TGSRTC-SL-4120",
            rtc_bus_tg,
            tgsrtc_op,
            route_wgl,
            3,
            3.5,
            0,
            Journey.SourceProvider.TGSRTC_REF,
            rtc_code="TGSRTC-4120",
            bookable=False,
        )
        JourneyProviderReference.objects.get_or_create(
            journey=j_tg,
            defaults={
                "provider_name": JourneyProviderReference.ProviderName.TGSRTC,
                "external_service_id": "TGSRTC-4120",
                "external_route_id": "HYD-WGL-NH163",
                "source_url": "https://www.tgsrtc.telangana.gov.in/open-data",
                "license_note": "Route/schedule reference only. Official RTC seat layouts/fares not retrieved.",
                "last_synced_at": timezone.now(),
            },
        )

        j_ap = ensure_journey(
            "APSRTC-GP-5508",
            rtc_bus_ap,
            apsrtc_op,
            route_vja,
            4,
            6,
            0,
            Journey.SourceProvider.APSRTC_REF,
            rtc_code="APSRTC-5508",
            bookable=False,
        )
        JourneyProviderReference.objects.get_or_create(
            journey=j_ap,
            defaults={
                "provider_name": JourneyProviderReference.ProviderName.APSRTC,
                "external_service_id": "APSRTC-5508",
                "external_route_id": "HYD-VJA-NH65",
                "source_url": "https://www.apsrtconline.in/",
                "license_note": "Schedule reference only. Official RTC seat layouts/fares not retrieved.",
                "last_synced_at": timezone.now(),
            },
        )

        self.stdout.write(
            self.style.SUCCESS(
                f"Seeded BusTripAlert platform data (today={today}, accounts + fleet + private & RTC reference journeys)."
            )
        )
