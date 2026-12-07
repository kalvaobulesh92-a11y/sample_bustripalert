# Hyderabad route dataset

## What is included

The JSON files contain a deterministic subset of published TGSRTC GTFS records:

- 584 unique stops with published names and coordinates.
- 50 distinct directional route records with source, destination, and ordered stop paths.
- 1,499 route-specific ordered stop records, including 1,399 intermediate-stop occurrences.
- Published GTFS route geometry for all 50 selected routes.
- No inferred route distances or trip durations.
- No GPS vehicle positions; `gps_tracking_config.json` intentionally has null coordinates and `GPS_UNAVAILABLE`.

The route subset is constrained to Hyderabad and surrounding-area endpoints found in the published feed. Route names and paths are deduplicated by normalized endpoint and stop names. These are dataset-validated records, not field-surveyed locations. `PUBLISHED_GTFS_STRUCTURALLY_VALIDATED_NOT_FIELD_SURVEYED` means that the records and references were validated against the feed; it does not mean that a route or stop was independently visited or confirmed on the ground.

## Provenance and licence

- Official open-data portal: <https://www.tgsrtc.telangana.gov.in/open-data>
- Source snapshot date: **2026-09-25**; GTFS feed version: `20260901`.
- The snapshot was obtained from the licensed mirror at commit [`a53ab2ae775c094b9c2c15b09449a652a0cad64c`](https://github.com/reclaimchennai/tgsrtc/tree/a53ab2ae775c094b9c2c15b09449a652a0cad64c), not downloaded directly through the TGSRTC request form.
- The mirror maintainer identifies the original TGSRTC GTFS subset separately from community-added records. This import excludes route, trip, and stop IDs prefixed `tgc-`.
- The mirror repository declares ODbL 1.0 / Database Contents License 1.0 and requests attribution to reclaim.city and upstream sources. TGSRTC open-data terms require the attribution **“Contains data provided by TGSRTC”** and prohibit implying endorsement. Each JSON record retains source, source URL, licence, and verification-status fields.
- Source archive SHA-256: `046bd2c2de2aa511cd514583bd3341256107641b0034dc0116ce56a3cd3d398c`.

The snapshot is about 73 days old as of 2026-12-07 and may no longer reflect current services. It is not a direct verification of live operations. Before production redistribution or commercial use, review the current TGSRTC terms and obtain the latest data through the official access process.

## Files and schema

- `hyderabad_locations.json`: unique GTFS stops, coordinates, source provenance, and explicit verification status. Locality and district are left unset because the source did not provide verified locality/district fields; raw source stop descriptions are kept separate.
- `hyderabad_routes.json`: 50 route records with published route code and name, endpoints, ordered stop IDs, GeoJSON LineString geometry, provenance, source snapshot date, and null distance/duration where the feed does not support those claims.
- `hyderabad_route_stops.json`: route-specific stop order and published stop coordinates; no unsupported distance between stops is added.
- `gps_tracking_config.json`: provider-independent placeholder. No provider, vehicle, journey, or location is configured.

## Validate and import

From `backend/`:

```powershell
python manage.py validate_hyderabad_routes
python manage.py migrate
python manage.py import_hyderabad_routes
```

Validation does not modify the database. Import validates all four JSON files, checks IDs, endpoint and intermediate-stop references, coordinates, duplicate routes, and geometry, then performs an atomic idempotent upsert. It only updates route/stop records with the `TGSRTC:` external-ID prefix and the dataset-import status row; it does not delete or reset users, journeys, bookings, or unrelated route records. Re-importing refreshes the matching imported records and their ordered stops.

The successful import timestamp and counts are available at `GET /api/v1/hyderabad-dataset/status/`. Public read-only APIs are:

- `GET /api/v1/stops/?search=...&page=1&page_size=1000`
- `GET /api/v1/routes/?source_id=...&destination_id=...&page=1&page_size=1000`
- `GET /api/v1/routes/<route-id>/` for ordered stops and geometry

Stop and route list responses are paginated (default page size 10, maximum requested page size 1,000). Search is case-insensitive and ignores spacing differences.

## Application and map behavior

Operator private journey creation requires selecting a verified source and destination and then a matching route in the same direction. TGSRTC-derived static routes are separate from RTC-linked journey creation. Customer journey cards can request the static published route map and ordered stops; geometry is never treated as live GPS.

Maps use OpenStreetMap tiles and include attribution. Follow the [OpenStreetMap tile usage policy](https://operations.osmfoundation.org/policies/tiles/); the public tile server is not a bulk-download or guaranteed production tile service. Use an appropriately licensed tile provider for high-volume deployments.

The existing tracking endpoint accepts operator-submitted coordinates for private-bus journeys. Such events are identified in the API as `OPERATOR_REPORTED_FRESH` or `OPERATOR_REPORTED_STALE`; they are not device/provider-authorized GPS and are not drawn as a live map marker. No authorized real GPS provider or vehicle matching is configured. Do not populate the sample GPS configuration with fabricated coordinates.

## Known limitations

- The data has not been field-surveyed. GTFS stop coordinates and schedule/shape records are published source data, not a guarantee of current operations.
- APSRTC is not represented in this dataset.
- No route distance, estimated duration, fare, bus seat availability, official ticketing, or live ETA is derived from these static records.
- TGSRTC route and stop records must be refreshed from an authorized current source before operational use.
