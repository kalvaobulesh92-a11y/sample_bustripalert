import copy

from django.core.management import call_command
from django.test import TestCase
from rest_framework.test import APITestCase

from .datasets import DatasetValidationError, load_hyderabad_dataset, validate_hyderabad_payloads
from .models import Route, RouteDatasetImport, RouteStop, Stop


class HyderabadDatasetValidationTests(TestCase):
    def setUp(self):
        self.payloads = load_hyderabad_dataset()

    def test_dataset_has_complete_routes_stops_and_published_geometry(self):
        result = validate_hyderabad_payloads(self.payloads)
        self.assertGreaterEqual(result["route_count"], 50)
        self.assertGreater(result["location_count"], 0)
        self.assertGreater(result["route_stop_count"], result["route_count"])
        self.assertEqual(result["geometry_count"], result["route_count"])

    def test_duplicate_location_id_is_rejected(self):
        payloads = copy.deepcopy(self.payloads)
        payloads["locations"]["locations"].append(payloads["locations"]["locations"][0])
        with self.assertRaisesRegex(DatasetValidationError, "Duplicate location_id"):
            validate_hyderabad_payloads(payloads)

    def test_inconsistent_source_type_is_rejected(self):
        payloads = copy.deepcopy(self.payloads)
        payloads["locations"]["locations"][0]["source_type"] = "COMMUNITY"
        with self.assertRaisesRegex(DatasetValidationError, "source type inconsistent"):
            validate_hyderabad_payloads(payloads)

    def test_invalid_archive_hash_is_rejected(self):
        payloads = copy.deepcopy(self.payloads)
        payloads["routes"]["metadata"]["source_archive_sha256"] = "not-a-hash"
        with self.assertRaisesRegex(DatasetValidationError, "SHA-256"):
            validate_hyderabad_payloads(payloads)

    def test_duplicate_route_id_is_rejected(self):
        payloads = copy.deepcopy(self.payloads)
        payloads["routes"]["routes"].append(payloads["routes"]["routes"][0])
        with self.assertRaisesRegex(DatasetValidationError, "Duplicate route_id"):
            validate_hyderabad_payloads(payloads)

    def test_duplicate_endpoint_route_is_rejected_even_with_a_different_route_id(self):
        payloads = copy.deepcopy(self.payloads)
        first, second = payloads["routes"]["routes"][:2]
        second["source_location_id"] = first["source_location_id"]
        second["destination_location_id"] = first["destination_location_id"]
        second["ordered_stop_ids"] = list(first["ordered_stop_ids"])
        with self.assertRaisesRegex(DatasetValidationError, "Duplicate route endpoints"):
            validate_hyderabad_payloads(payloads)

    def test_missing_source_location_is_rejected(self):
        payloads = copy.deepcopy(self.payloads)
        payloads["routes"]["routes"][0]["source_location_id"] = "missing"
        with self.assertRaisesRegex(DatasetValidationError, "missing source location"):
            validate_hyderabad_payloads(payloads)

    def test_invalid_coordinate_is_rejected(self):
        payloads = copy.deepcopy(self.payloads)
        payloads["locations"]["locations"][0]["latitude"] = 91
        with self.assertRaisesRegex(DatasetValidationError, "invalid latitude/longitude"):
            validate_hyderabad_payloads(payloads)

    def test_missing_intermediate_stop_record_is_rejected(self):
        payloads = copy.deepcopy(self.payloads)
        first_route = payloads["routes"]["routes"][0]["route_id"]
        payloads["route_stops"]["route_stops"] = [
            item for item in payloads["route_stops"]["route_stops"]
            if not (item["route_id"] == first_route and item["stop_sequence"] == 2)
        ]
        with self.assertRaisesRegex(DatasetValidationError, "ordered_stop_ids do not match"):
            validate_hyderabad_payloads(payloads)

    def test_gps_unavailable_configuration_rejects_coordinates(self):
        payloads = copy.deepcopy(self.payloads)
        payloads["gps"]["last_known_latitude"] = 17.385
        with self.assertRaisesRegex(DatasetValidationError, "must not contain a vehicle or coordinates"):
            validate_hyderabad_payloads(payloads)


class HyderabadDatasetImportTests(TestCase):
    def test_import_command_is_idempotent_and_records_import_time(self):
        first_output = []
        second_output = []
        call_command("import_hyderabad_routes", stdout=_ListWriter(first_output))
        first_location_count = Stop.objects.filter(external_id__startswith="TGSRTC:").count()
        first_route_count = Route.objects.filter(external_id__startswith="TGSRTC:").count()
        first_stop_count = RouteStop.objects.filter(route__external_id__startswith="TGSRTC:").count()
        call_command("import_hyderabad_routes", stdout=_ListWriter(second_output))

        self.assertEqual(first_location_count, 584)
        self.assertEqual(first_route_count, 50)
        self.assertEqual(first_stop_count, 1499)
        self.assertEqual(Stop.objects.filter(external_id__startswith="TGSRTC:").count(), first_location_count)
        self.assertEqual(Route.objects.filter(external_id__startswith="TGSRTC:").count(), first_route_count)
        self.assertEqual(RouteStop.objects.filter(route__external_id__startswith="TGSRTC:").count(), first_stop_count)
        self.assertIn("50 new routes", first_output[0])
        self.assertIn("50 updated routes", second_output[0])
        self.assertEqual(RouteDatasetImport.objects.count(), 1)

    def test_validation_command_does_not_change_database_records(self):
        before = (Stop.objects.count(), Route.objects.count(), RouteStop.objects.count())
        output = []
        call_command("validate_hyderabad_routes", stdout=_ListWriter(output))
        self.assertEqual((Stop.objects.count(), Route.objects.count(), RouteStop.objects.count()), before)
        self.assertIn("584 locations, 50 routes", output[0])


class HyderabadGeographyAPITests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("import_hyderabad_routes", stdout=_ListWriter([]))

    def test_anonymous_route_and_stop_listing_is_available_with_pagination(self):
        stop_response = self.client.get("/api/v1/stops/?page_size=1000")
        route_response = self.client.get("/api/v1/routes/?page_size=1000")
        self.assertEqual(stop_response.status_code, 200)
        self.assertEqual(route_response.status_code, 200)
        self.assertEqual(stop_response.data["count"], 584)
        self.assertEqual(route_response.data["count"], 50)

    def test_route_filtering_accepts_selected_source_and_destination(self):
        route = Route.objects.filter(external_id__startswith="TGSRTC:").first()
        response = self.client.get("/api/v1/routes/", {
            "source_id": route.source_id,
            "destination_id": route.destination_id,
        })
        self.assertEqual(response.status_code, 200)
        self.assertEqual([item["id"] for item in response.data["results"]], [route.id])

    def test_invalid_selected_stop_id_is_a_client_error(self):
        response = self.client.get("/api/v1/routes/?source_id=not-a-stop")
        self.assertEqual(response.status_code, 400)

    def test_route_search_ignores_case_and_spacing(self):
        route = Route.objects.filter(external_id__startswith="TGSRTC:").first()
        source_name = route.source.name
        response = self.client.get("/api/v1/routes/", {"source": "".join(source_name.split()).swapcase()})
        self.assertEqual(response.status_code, 200)
        self.assertIn(route.id, [item["id"] for item in response.data["results"]])

    def test_route_search_matches_published_route_code(self):
        route = Route.objects.filter(external_id__startswith="TGSRTC:").exclude(route_code="").first()
        response = self.client.get("/api/v1/routes/", {"search": route.route_code})
        self.assertEqual(response.status_code, 200)
        self.assertIn(route.id, [item["id"] for item in response.data["results"]])

    def test_route_detail_returns_published_geometry_and_ordered_stops(self):
        route = Route.objects.filter(external_id__startswith="TGSRTC:").first()
        response = self.client.get(f"/api/v1/routes/{route.id}/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["route_geometry"]["type"], "LineString")
        self.assertEqual(response.data["ordered_stops"][0]["stop"]["id"], route.source_id)

    def test_status_reports_source_and_database_import_counts(self):
        response = self.client.get("/api/v1/hyderabad-dataset/status/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["import_status"], "IMPORTED")
        self.assertEqual(response.data["imported_counts"]["routes"], 50)
        self.assertEqual(response.data["gps_status"], "GPS_UNAVAILABLE")
        self.assertFalse(response.data["records_are_field_surveyed"])


class _ListWriter:
    def __init__(self, output):
        self.output = output

    def write(self, message):
        self.output.append(str(message))

