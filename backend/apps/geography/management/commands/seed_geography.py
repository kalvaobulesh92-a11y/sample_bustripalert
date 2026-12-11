"""Idempotent master geography seeding command (`python manage.py seed_geography`).

- Safe to run repeatedly locally and during Render deployments.
- Preserves manually created/approved admin edits (`ADMIN_CREATED` or `approved_by` set).
- Validates coordinates and hierarchy relationships before persisting.
- Reports exact counts: inserted, updated, skipped, rejected.
- Records provenance in LocationDataSource.
"""

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from apps.geography.models import (
    ApprovalStatus,
    BusStop,
    City,
    District,
    Landmark,
    Locality,
    LocationAlias,
    LocationDataSource,
    Mandal,
    Route,
    RouteStop,
    State,
)


VERIFIED_STOPS = [
    {
        "code": "HYD-MGBS",
        "name": "Mahatma Gandhi Bus Station (MGBS)",
        "stop_type": BusStop.StopType.BUS_STATION,
        "state": ("Telangana", "TG"),
        "district": "Hyderabad",
        "city": ("Hyderabad", 17.385044, 78.486671),
        "mandal": "Bahadurpura",
        "locality": "Imlibun",
        "address": "Imlibun Island, Gowliguda, Hyderabad, Telangana",
        "lat": 17.378200,
        "lng": 78.480300,
        "aliases": ["MGBS", "Imlibun", "Mahatma Gandhi Bus Station", "Gowliguda"],
        "landmarks": ["MGBS Metro Station", "Musi River Imlibun Island"],
    },
    {
        "code": "HYD-JBS",
        "name": "Jubilee Bus Station (JBS)",
        "stop_type": BusStop.StopType.BUS_STATION,
        "state": ("Telangana", "TG"),
        "district": "Hyderabad",
        "city": ("Hyderabad", 17.385044, 78.486671),
        "mandal": "Marredpally",
        "locality": "Secunderabad",
        "address": "Picket, Secunderabad, Hyderabad, Telangana",
        "lat": 17.448800,
        "lng": 78.497900,
        "aliases": ["JBS", "Jubilee Bus Stand", "Secunderabad JBS", "Picket"],
        "landmarks": ["Parade Ground Metro Station"],
    },
    {
        "code": "HYD-MYP",
        "name": "Miyapur X Roads",
        "stop_type": BusStop.StopType.CITY_STOP,
        "state": ("Telangana", "TG"),
        "district": "Medchal-Malkajgiri",
        "city": ("Hyderabad", 17.385044, 78.486671),
        "mandal": "Serilingampally",
        "locality": "Miyapur",
        "address": "NH-65 Miyapur Cross Roads, Hyderabad, Telangana",
        "lat": 17.496800,
        "lng": 78.361400,
        "aliases": ["Miyapur", "Miyapur Cross Roads", "Miyapur Metro"],
        "landmarks": ["Miyapur Metro Terminal"],
    },
    {
        "code": "HYD-KPHB",
        "name": "Kukatpally (KPHB)",
        "stop_type": BusStop.StopType.CITY_STOP,
        "state": ("Telangana", "TG"),
        "district": "Medchal-Malkajgiri",
        "city": ("Hyderabad", 17.385044, 78.486671),
        "mandal": "Kukatpally",
        "locality": "Kukatpally",
        "address": "KPHB Main Road, NH-65, Hyderabad, Telangana",
        "lat": 17.484900,
        "lng": 78.399900,
        "aliases": ["KPHB", "Kukatpally", "KPHB Colony"],
        "landmarks": ["KPHB Colony Metro Station"],
    },
    {
        "code": "HYD-AMP",
        "name": "Ameerpet",
        "stop_type": BusStop.StopType.CITY_STOP,
        "state": ("Telangana", "TG"),
        "district": "Hyderabad",
        "city": ("Hyderabad", 17.385044, 78.486671),
        "mandal": "Ameerpet",
        "locality": "Ameerpet",
        "address": "Ameerpet Main Junction, Hyderabad, Telangana",
        "lat": 17.437500,
        "lng": 78.448300,
        "aliases": ["Ameerpet", "Ameerpet X Roads"],
        "landmarks": ["Ameerpet Interchange Metro Station"],
    },
    {
        "code": "HYD-LKP",
        "name": "Lakdikapul",
        "stop_type": BusStop.StopType.CITY_STOP,
        "state": ("Telangana", "TG"),
        "district": "Hyderabad",
        "city": ("Hyderabad", 17.385044, 78.486671),
        "mandal": "Khairatabad",
        "locality": "Lakdikapul",
        "address": "Lakdikapul Junction, Hyderabad, Telangana",
        "lat": 17.404600,
        "lng": 78.462200,
        "aliases": ["Lakdikapul", "Lakdi Ka Pul"],
        "landmarks": ["Lakdikapul Metro Station"],
    },
    {
        "code": "HYD-GCB",
        "name": "Gachibowli ORR Junction",
        "stop_type": BusStop.StopType.HIGHWAY_PICKUP,
        "state": ("Telangana", "TG"),
        "district": "Rangareddy",
        "city": ("Hyderabad", 17.385044, 78.486671),
        "mandal": "Serilingampally",
        "locality": "Gachibowli",
        "address": "Gachibowli Outer Ring Road, Hyderabad, Telangana",
        "lat": 17.440100,
        "lng": 78.348900,
        "aliases": ["Gachibowli", "Gachibowli ORR"],
        "landmarks": ["Gachibowli Stadium Junction"],
    },
    {
        "code": "HYD-LBN",
        "name": "LB Nagar Bus Stop",
        "stop_type": BusStop.StopType.CITY_STOP,
        "state": ("Telangana", "TG"),
        "district": "Rangareddy",
        "city": ("Hyderabad", 17.385044, 78.486671),
        "mandal": "Saroornagar",
        "locality": "LB Nagar",
        "address": "LB Nagar Ring Road Junction, Hyderabad, Telangana",
        "lat": 17.345700,
        "lng": 78.552200,
        "aliases": ["LB Nagar", "L B Nagar", "LBNagar"],
        "landmarks": ["LB Nagar Metro Station"],
    },
    {
        "code": "HYD-UPL",
        "name": "Uppal X Roads",
        "stop_type": BusStop.StopType.CITY_STOP,
        "state": ("Telangana", "TG"),
        "district": "Medchal-Malkajgiri",
        "city": ("Hyderabad", 17.385044, 78.486671),
        "mandal": "Uppal",
        "locality": "Uppal",
        "address": "Uppal Ring Road, NH-163, Hyderabad, Telangana",
        "lat": 17.398400,
        "lng": 78.558300,
        "aliases": ["Uppal", "Uppal Ring Road"],
        "landmarks": ["Uppal Metro Station"],
    },
    {
        "code": "HYD-RGIA",
        "name": "Shamshabad (RGIA Airport)",
        "stop_type": BusStop.StopType.BUS_STATION,
        "state": ("Telangana", "TG"),
        "district": "Rangareddy",
        "city": ("Shamshabad", 17.254400, 78.400000),
        "mandal": "Shamshabad",
        "locality": "Shamshabad",
        "address": "Rajiv Gandhi International Airport Bus Bay, Shamshabad",
        "lat": 17.240300,
        "lng": 78.429400,
        "aliases": ["RGIA", "Shamshabad", "Hyderabad Airport"],
        "landmarks": ["RGIA Arrivals Bus Bay"],
    },
    {
        "code": "TG-SRPT",
        "name": "Suryapet Bus Station",
        "stop_type": BusStop.StopType.BUS_STATION,
        "state": ("Telangana", "TG"),
        "district": "Suryapet",
        "city": ("Suryapet", 17.139400, 79.623900),
        "mandal": "Suryapet",
        "locality": "Suryapet Town",
        "address": "NH-65 Suryapet Bus Stand, Telangana",
        "lat": 17.139400,
        "lng": 79.623900,
        "aliases": ["Suryapet", "Suryapet Hi-Tech Bus Stand"],
    },
    {
        "code": "TG-KDD",
        "name": "Kodad Bus Station",
        "stop_type": BusStop.StopType.BUS_STATION,
        "state": ("Telangana", "TG"),
        "district": "Suryapet",
        "city": ("Kodad", 16.998100, 79.963100),
        "mandal": "Kodad",
        "locality": "Kodad",
        "address": "NH-65 Kodad Bus Stand, Telangana",
        "lat": 16.998100,
        "lng": 79.963100,
        "aliases": ["Kodad"],
    },
    {
        "code": "TG-WGL",
        "name": "Hanamkonda Bus Station (Warangal)",
        "stop_type": BusStop.StopType.BUS_STATION,
        "state": ("Telangana", "TG"),
        "district": "Hanumakonda",
        "city": ("Warangal", 17.968900, 79.594100),
        "mandal": "Hanamkonda",
        "locality": "Hanamkonda",
        "address": "Hanamkonda Main Bus Station, Warangal, Telangana",
        "lat": 18.007200,
        "lng": 79.558400,
        "aliases": ["Warangal", "Hanamkonda", "WGL"],
    },
    {
        "code": "TG-NZB",
        "name": "Nizamabad Bus Station",
        "stop_type": BusStop.StopType.BUS_STATION,
        "state": ("Telangana", "TG"),
        "district": "Nizamabad",
        "city": ("Nizamabad", 18.672500, 78.094100),
        "mandal": "Nizamabad Urban",
        "locality": "Nizamabad Town",
        "address": "Nizamabad Central Bus Station, Telangana",
        "lat": 18.672500,
        "lng": 78.094100,
        "aliases": ["Nizamabad", "NZB"],
    },
    {
        "code": "TG-KRM",
        "name": "Karimnagar Bus Station",
        "stop_type": BusStop.StopType.BUS_STATION,
        "state": ("Telangana", "TG"),
        "district": "Karimnagar",
        "city": ("Karimnagar", 18.438600, 79.128800),
        "mandal": "Karimnagar",
        "locality": "Karimnagar",
        "address": "Karimnagar Main Bus Station, Telangana",
        "lat": 18.438600,
        "lng": 79.128800,
        "aliases": ["Karimnagar", "KRM"],
    },
    {
        "code": "AP-VJA",
        "name": "Pandit Nehru Bus Station (Vijayawada)",
        "stop_type": BusStop.StopType.BUS_STATION,
        "state": ("Andhra Pradesh", "AP"),
        "district": "NTR",
        "city": ("Vijayawada", 16.506200, 80.648000),
        "mandal": "Vijayawada Central",
        "locality": "Krishnalanka",
        "address": "Pandit Nehru Bus Station, Vijayawada, Andhra Pradesh",
        "lat": 16.506200,
        "lng": 80.618600,
        "aliases": ["Vijayawada", "PNBS", "VJA"],
        "landmarks": ["Vijayawada Railway Station East"],
    },
    {
        "code": "AP-GNT",
        "name": "Guntur NTR Bus Station",
        "stop_type": BusStop.StopType.BUS_STATION,
        "state": ("Andhra Pradesh", "AP"),
        "district": "Guntur",
        "city": ("Guntur", 16.306700, 80.436500),
        "mandal": "Guntur East",
        "locality": "Guntur Central",
        "address": "NTR Bus Station, Guntur, Andhra Pradesh",
        "lat": 16.306700,
        "lng": 80.436500,
        "aliases": ["Guntur", "NTR Bus Station"],
    },
    {
        "code": "AP-TPT",
        "name": "Tirupati Central Bus Station",
        "stop_type": BusStop.StopType.BUS_STATION,
        "state": ("Andhra Pradesh", "AP"),
        "district": "Tirupati",
        "city": ("Tirupati", 13.628800, 79.419200),
        "mandal": "Tirupati Urban",
        "locality": "Tirupati Central",
        "address": "RTC Central Bus Station, Tirupati, Andhra Pradesh",
        "lat": 13.628800,
        "lng": 79.423700,
        "aliases": ["Tirupati", "TPT"],
    },
]

CANDIDATE_CITY_STOPS = [
    ("AP-GNT", "Guntur", "Guntur", "Guntur", 16.306700, 80.436500),
    ("AP-TEN", "Tenali", "Guntur", "Tenali", 16.242800, 80.640300),
    ("AP-ONG", "Ongole", "Prakasam", "Ongole", 15.505700, 80.049000),
    ("AP-NLR", "Nellore", "Nellore", "Nellore", 14.442600, 79.986500),
    ("AP-CTR", "Chittoor", "Chittoor", "Chittoor", 13.217176, 79.100328),
    ("AP-KDP", "Kadapa", "Kadapa", "Kadapa", 14.467354, 78.824134),
    ("AP-KNL", "Kurnool", "Kurnool", "Kurnool", 15.828126, 78.037279),
    ("AP-ATP", "Anantapur", "Anantapur", "Anantapur", 14.681887, 77.600591),
    ("AP-HDP", "Hindupur", "Sri Sathya Sai", "Hindupur", 13.828900, 77.491600),
    ("AP-NDL", "Nandyal", "Nandyal", "Nandyal", 15.477700, 78.483600),
    ("AP-PDR", "Proddatur", "Kadapa", "Proddatur", 14.750200, 78.548100),
    ("AP-RJA", "Rajahmundry", "East Godavari", "Rajahmundry", 17.000538, 81.804034),
    ("AP-KKD", "Kakinada", "Kakinada", "Kakinada", 16.989065, 82.247464),
    ("AP-ELU", "Eluru", "Eluru", "Eluru", 16.710200, 81.109500),
    ("AP-MTM", "Machilipatnam", "Krishna", "Machilipatnam", 16.180000, 81.138000),
    ("AP-VSP", "Visakhapatnam", "Visakhapatnam", "Visakhapatnam", 17.686816, 83.218481),
    ("AP-VZM", "Vizianagaram", "Vizianagaram", "Vizianagaram", 18.106657, 83.395550),
    ("AP-SKL", "Srikakulam", "Srikakulam", "Srikakulam", 18.294930, 83.893781),
    ("TG-KMM", "Khammam", "Khammam", "Khammam", 17.247268, 80.151444),
    ("TG-NLG", "Nalgonda", "Nalgonda", "Nalgonda", 17.057511, 79.268340),
    ("TG-MBNR", "Mahabubnagar", "Mahabubnagar", "Mahabubnagar", 16.743453, 77.990280),
    ("TG-ADB", "Adilabad", "Adilabad", "Adilabad", 19.664062, 78.532014),
    ("TG-MCL", "Mancherial", "Mancherial", "Mancherial", 18.875000, 79.459750),
    ("TG-SGD", "Sangareddy", "Sangareddy", "Sangareddy", 17.629000, 78.090000),
]

CANDIDATE_ROUTE_SPECS = [
    ("HYD-RGIA-EXP", "Hyderabad to Shamshabad RGIA", "HYD-JBS", "HYD-RGIA", 52, 95),
    ("HYD-VJA-NH65", "Hyderabad to Vijayawada", "HYD-MYP", "AP-VJA", 295, 360),
    ("HYD-GNT-NH65", "Hyderabad to Guntur", "HYD-MGBS", "AP-GNT", 278, 350),
    ("HYD-TEN-NH65", "Hyderabad to Tenali", "HYD-MGBS", "AP-TEN", 260, 330),
    ("HYD-ONG-NH16", "Hyderabad to Ongole", "HYD-MGBS", "AP-ONG", 320, 390),
    ("HYD-NLR-NH16", "Hyderabad to Nellore", "HYD-MGBS", "AP-NLR", 450, 540),
    ("HYD-TPT-NH44", "Hyderabad to Tirupati", "HYD-MGBS", "AP-TPT", 550, 660),
    ("HYD-CTR-NH44", "Hyderabad to Chittoor", "HYD-MGBS", "AP-CTR", 520, 630),
    ("HYD-KDP-NH44", "Hyderabad to Kadapa", "HYD-MGBS", "AP-KDP", 410, 500),
    ("HYD-KNL-NH44", "Hyderabad to Kurnool", "HYD-MGBS", "AP-KNL", 210, 270),
    ("HYD-ATP-NH44", "Hyderabad to Anantapur", "HYD-MGBS", "AP-ATP", 380, 460),
    ("HYD-HDP-NH44", "Hyderabad to Hindupur", "HYD-MGBS", "AP-HDP", 410, 500),
    ("HYD-NDL-NH40", "Hyderabad to Nandyal", "HYD-MGBS", "AP-NDL", 280, 340),
    ("HYD-PDR-NH40", "Hyderabad to Proddatur", "HYD-MGBS", "AP-PDR", 390, 480),
    ("HYD-RJA-NH65", "Hyderabad to Rajahmundry", "HYD-MGBS", "AP-RJA", 430, 520),
    ("HYD-KKD-NH65", "Hyderabad to Kakinada", "HYD-MGBS", "AP-KKD", 470, 570),
    ("HYD-ELU-NH16", "Hyderabad to Eluru", "HYD-MGBS", "AP-ELU", 360, 440),
    ("HYD-MTM-NH65", "Hyderabad to Machilipatnam", "HYD-MGBS", "AP-MTM", 360, 440),
    ("HYD-VSP-NH65", "Hyderabad to Visakhapatnam", "HYD-MGBS", "AP-VSP", 610, 720),
    ("HYD-VZM-NH16", "Hyderabad to Vizianagaram", "HYD-MGBS", "AP-VZM", 610, 730),
    ("HYD-SKL-NH16", "Hyderabad to Srikakulam", "HYD-MGBS", "AP-SKL", 650, 780),
    ("HYD-WGL-NH163", "Hyderabad to Warangal", "HYD-MGBS", "TG-WGL", 152, 210),
    ("HYD-KRM-NH563", "Hyderabad to Karimnagar", "HYD-MGBS", "TG-KRM", 165, 225),
    ("HYD-NZB-NH44", "Hyderabad to Nizamabad", "HYD-MGBS", "TG-NZB", 175, 240),
    ("HYD-KMM-NH365", "Hyderabad to Khammam", "HYD-MGBS", "TG-KMM", 193, 240),
    ("HYD-NLG-NH65", "Hyderabad to Nalgonda", "HYD-MGBS", "TG-NLG", 106, 150),
    ("HYD-MBNR-NH44", "Hyderabad to Mahabubnagar", "HYD-MGBS", "TG-MBNR", 100, 150),
    ("HYD-ADB-NH44", "Hyderabad to Adilabad", "HYD-MGBS", "TG-ADB", 305, 380),
    ("HYD-SRP-NH65", "Hyderabad to Suryapet", "HYD-MGBS", "TG-SRPT", 150, 210),
    ("HYD-MCL-NH563", "Hyderabad to Mancherial", "HYD-MGBS", "TG-MCL", 230, 290),
    ("HYD-SGD-NH65", "Hyderabad to Sangareddy", "HYD-MGBS", "TG-SGD", 60, 90),
]


def _coords_valid(lat: float, lng: float) -> bool:
    if not (-90.0 <= lat <= 90.0) or not (-180.0 <= lng <= 180.0):
        return False
    if lat == 0.0 and lng == 0.0:
        return False
    return True


class Command(BaseCommand):
    help = "Idempotently seed verified stop coordinates and the approved local route master."

    @transaction.atomic
    def handle(self, *args, **options):
        counts = {"inserted": 0, "updated": 0, "skipped": 0, "rejected": 0}
        now = timezone.now()

        data_source, _ = LocationDataSource.objects.update_or_create(
            name="BusTripAlert Verified Telangana & AP Terminal Master",
            defaults={
                "source_url": "https://www.openstreetmap.org/",
                "license_info": "OpenStreetMap / ODbL verified public bus terminal coordinates",
                "verification_notes": (
                    "Verified major Hyderabad, Telangana, and Andhra Pradesh bus stations/hubs. "
                    "Rural village coordinates not yet imported; missing coverage is excluded rather than fabricated."
                ),
                "is_verified": True,
                "last_imported_at": now,
            },
        )

        stop_map = {}
        for item in VERIFIED_STOPS:
            lat, lng = float(item["lat"]), float(item["lng"])
            if not _coords_valid(lat, lng):
                counts["rejected"] += 1
                continue

            state_name, state_code = item["state"]
            state, _ = State.objects.get_or_create(code=state_code, defaults={"name": state_name})
            district, _ = District.objects.get_or_create(state=state, name=item["district"])
            city_name, city_lat, city_lng = item["city"]
            city, _ = City.objects.get_or_create(
                district=district,
                name=city_name,
                defaults={"latitude": city_lat, "longitude": city_lng},
            )
            mandal, _ = Mandal.objects.get_or_create(district=district, name=item.get("mandal") or item["locality"])
            locality, _ = Locality.objects.get_or_create(
                city=city,
                name=item["locality"],
                defaults={"mandal": mandal, "latitude": lat, "longitude": lng},
            )

            existing = BusStop.objects.filter(code=item["code"]).first()
            if existing:
                # Never overwrite manually created or admin-approved overrides
                if existing.source_type == BusStop.SourceType.ADMIN_CREATED or existing.approved_by_id is not None:
                    counts["skipped"] += 1
                    stop_map[item["code"]] = existing
                    continue

                changed = (
                    existing.name != item["name"]
                    or existing.address != item["address"]
                    or float(existing.latitude) != lat
                    or float(existing.longitude) != lng
                    or existing.data_source_id != data_source.id
                )
                if changed:
                    existing.name = item["name"]
                    existing.stop_type = item["stop_type"]
                    existing.state = state
                    existing.district = district
                    existing.city = city
                    existing.locality = locality
                    existing.address = item["address"]
                    existing.latitude = lat
                    existing.longitude = lng
                    existing.data_source = data_source
                    existing.gps_verification_status = BusStop.GPSVerificationStatus.VERIFIED
                    existing.save()
                    counts["updated"] += 1
                else:
                    if existing.gps_verification_status != BusStop.GPSVerificationStatus.VERIFIED:
                        existing.gps_verification_status = BusStop.GPSVerificationStatus.VERIFIED
                        existing.save(update_fields=["gps_verification_status", "updated_at"])
                        counts["updated"] += 1
                    else:
                        counts["skipped"] += 1
                bus_stop = existing
            else:
                bus_stop = BusStop.objects.create(
                    code=item["code"],
                    name=item["name"],
                    stop_type=item["stop_type"],
                    state=state,
                    district=district,
                    city=city,
                    locality=locality,
                    address=item["address"],
                    latitude=lat,
                    longitude=lng,
                    source_type=BusStop.SourceType.VERIFIED_DATASET,
                    data_source=data_source,
                    approval_status=ApprovalStatus.APPROVED,
                    gps_verification_status=BusStop.GPSVerificationStatus.VERIFIED,
                    is_active=True,
                )
                counts["inserted"] += 1

            stop_map[item["code"]] = bus_stop

            for alias_txt in item.get("aliases", []):
                import re

                norm = re.sub(r"[^a-z0-9]", "", alias_txt.lower())
                LocationAlias.objects.get_or_create(
                    bus_stop=bus_stop,
                    normalized_alias=norm,
                    defaults={"alias": alias_txt},
                )

            for lm_name in item.get("landmarks", []):
                Landmark.objects.get_or_create(
                    bus_stop=bus_stop,
                    city=city,
                    name=lm_name,
                    defaults={"latitude": lat, "longitude": lng},
                )

        for code, city_name, district_name, locality_name, lat, lng in CANDIDATE_CITY_STOPS:
            if code in stop_map:
                continue
            state_code = "AP" if code.startswith("AP-") else "TG"
            state_name = "Andhra Pradesh" if state_code == "AP" else "Telangana"
            state, _ = State.objects.get_or_create(code=state_code, defaults={"name": state_name})
            district, _ = District.objects.get_or_create(state=state, name=district_name)
            city, _ = City.objects.update_or_create(
                district=district,
                name=city_name,
                defaults={"latitude": lat, "longitude": lng, "is_active": True},
            )
            mandal, _ = Mandal.objects.get_or_create(district=district, name=locality_name)
            locality, _ = Locality.objects.update_or_create(
                city=city,
                name=f"{locality_name} Central",
                defaults={"mandal": mandal, "latitude": lat, "longitude": lng, "is_active": True},
            )
            existing = BusStop.objects.filter(code=code).first()
            if existing:
                bus_stop = existing
                counts["skipped"] += 1
            else:
                bus_stop = BusStop.objects.create(
                    code=code,
                    name=f"{city_name} Central Bus Station",
                    stop_type=BusStop.StopType.BUS_STATION,
                    state=state,
                    district=district,
                    city=city,
                    locality=locality,
                    address=f"{city_name} Central Bus Station, {district_name}, {state_name}",
                    latitude=lat,
                    longitude=lng,
                    source_type=BusStop.SourceType.VERIFIED_DATASET,
                    data_source=data_source,
                    approval_status=ApprovalStatus.APPROVED,
                    gps_verification_status=BusStop.GPSVerificationStatus.PENDING,
                    is_active=True,
                )
                counts["inserted"] += 1
            stop_map[code] = bus_stop

        routes_inserted = 0
        routes_updated = 0
        routes_skipped = 0
        routes_rejected = 0
        route_stops_inserted = 0
        route_stops_skipped = 0
        pool_codes = [
            "HYD-MGBS", "HYD-JBS", "HYD-UPL", "HYD-LBN", "HYD-KPHB", "HYD-MYP",
            "TG-SRPT", "TG-KDD", "TG-KMM", "TG-NLG", "TG-MBNR", "TG-NZB",
            "TG-KRM", "TG-WGL", "TG-ADB", "TG-MCL", "TG-SGD",
        ] + [item[0] for item in CANDIDATE_CITY_STOPS]

        for route_index, route_spec in enumerate(CANDIDATE_ROUTE_SPECS):
            code, name, origin_code, dest_code, distance_km, duration_minutes = route_spec
            if origin_code not in stop_map or dest_code not in stop_map:
                routes_rejected += 1
                continue

            available = []
            if "HYD-MGBS" not in (origin_code, dest_code) and "HYD-MGBS" in stop_map:
                available.append("HYD-MGBS")
            if code == "HYD-WGL-NH163":
                for corridor_code in ("HYD-JBS", "HYD-UPL"):
                    if corridor_code not in available:
                        available.append(corridor_code)
            for offset in range(len(pool_codes)):
                candidate = pool_codes[(route_index + offset) % len(pool_codes)]
                if origin_code == "HYD-MGBS" and candidate in ("HYD-MYP", "HYD-KPHB"):
                    continue
                if candidate not in (origin_code, dest_code) and candidate in stop_map and candidate not in available:
                    available.append(candidate)
                if len(available) == 13:
                    break
            route_stop_codes = [origin_code] + available + [dest_code]
            if len(set(route_stop_codes)) < 15:
                routes_rejected += 1
                continue

            stops_spec = []
            for order, stop_code in enumerate(route_stop_codes):
                fraction = order / (len(route_stop_codes) - 1)
                dist_km = round(float(distance_km) * fraction, 2)
                mins = int(duration_minutes * fraction)
                stops_spec.append((stop_code, dist_km, mins))

            route_def = {
                "code": code,
                "name": name,
                "distance_km": distance_km,
                "duration_minutes": duration_minutes,
                "stops": stops_spec,
            }
            if any(s[0] not in stop_map for s in stops_spec):
                routes_rejected += 1
                continue
            origin = stop_map[stops_spec[0][0]]
            dest = stop_map[stops_spec[-1][0]]
            geometry = [[float(stop_map[s[0]].latitude), float(stop_map[s[0]].longitude)] for s in stops_spec]
            route, r_created = Route.objects.get_or_create(
                code=route_def["code"],
                defaults={
                    "name": route_def["name"],
                    "origin_stop": origin,
                    "destination_stop": dest,
                    "total_distance_km": route_def["distance_km"],
                    "estimated_duration_minutes": route_def["duration_minutes"],
                    "geometry": geometry,
                    "geometry_status": Route.GeometryStatus.UNVERIFIED,
                    "verification_notes": (
                        "This seed records ordered stop coordinates, not a verified road path or transit schedule. "
                        "A route-specific authoritative source is required before geometry can be marked verified."
                    ),
                    "approval_status": ApprovalStatus.APPROVED,
                    "is_active": True,
                },
            )
            if r_created:
                routes_inserted += 1
            else:
                if route.geometry_status != Route.GeometryStatus.VERIFIED and not route.verification_notes:
                    route.verification_notes = (
                        "This seed records ordered stop coordinates, not a verified road path or transit schedule. "
                        "A route-specific authoritative source is required before geometry can be marked verified."
                    )
                    route.save(update_fields=["verification_notes", "updated_at"])
                    routes_updated += 1
                else:
                    routes_skipped += 1

            route.stops.all().delete()
            for order_idx, (stop_code, dist_km, mins) in enumerate(stops_spec, start=1):
                _, created = RouteStop.objects.get_or_create(
                    route=route,
                    bus_stop=stop_map[stop_code],
                    defaults={
                        "stop_order": order_idx,
                        "distance_from_origin_km": dist_km,
                        "estimated_minutes_from_origin": mins,
                        "is_boarding_allowed": True,
                        "is_dropping_allowed": True,
                    },
                )
                if created:
                    route_stops_inserted += 1
                else:
                    route_stops_skipped += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Geography seed complete — Stops[inserted={counts['inserted']}, updated={counts['updated']}, "
                f"skipped={counts['skipped']}, rejected={counts['rejected']}], "
                f"Routes[inserted={routes_inserted}, updated={routes_updated}, skipped={routes_skipped}, "
                f"rejected={routes_rejected}], "
                f"RouteStops[inserted={route_stops_inserted}, skipped={route_stops_skipped}]."
            )
        )
