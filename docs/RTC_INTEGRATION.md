# APSRTC / TGSRTC journey integration

## What is implemented

Operators can create a private-bus journey or a BusTripAlert journey linked to a verified APSRTC/TGSRTC service at `/operator/journeys/new`. The RTC flow searches imported services, shows provider provenance, ordered stops and published stop times, then asks the operator to set BusTripAlert journey dates/times and a separate seat capacity/layout. The service's published route and schedule are not edited.

RTC service records are isolated by provider. Only active, verified services from an active feed are searchable. Each created RTC journey is associated with its creating operator, selected service and source route. Duplicate journeys for the same operator, service and departure are rejected. RTC-linked journeys use BusTripAlert-managed seats and do not claim RTC inventory, fares, ownership or ticketing.

When an operator opens the RTC journey option, the UI loads the first page for the selected corporation without requiring a search term. Provider changes reload the selected feed; optional search supports partial, case-insensitive, spacing-tolerant service IDs, names, routes, sources and destinations. Results use backend page-number pagination. The API returns `503 Service Unavailable` when there is no active authorized feed or no active verified service data; a valid feed with no search matches returns a normal empty page. The interface shows a retry action for unavailable/error states and does not fabricate results.

The backend has separate `APSRTCIntegrationService` and `TGSRTCIntegrationService` adapters. Both currently search the local imported snapshot and report `LIVE_GPS_UNAVAILABLE`; neither adapter connects to a remote service. A vehicle-matching helper accepts explicit candidate data and returns `NOT_SELECTED`, `FRESH`, `VEHICLE_NOT_MATCHED`, `STALE` or `LIVE_GPS_UNAVAILABLE`, but is not wired to a live provider feed.

## Current database state

The configured database is SQLite and currently has **0 APSRTC feeds, 0 APSRTC services, 0 TGSRTC feeds and 0 TGSRTC services**. A separate geography dataset now contains 50 static TGSRTC GTFS-derived route records, but those route/stop records are not RTC service/trip entries and do not populate the operator's RTC service picker. Therefore that picker still requires an authorized RTC feed import and staff verification. This is a data-availability limitation, not a fabricated-results fallback.

## TGSRTC static GTFS

Official source: [TGSRTC Open Data](https://www.tgsrtc.telangana.gov.in/open-data). The published source is static schedule/route data, not a live-vehicle feed. Review the current access and data-use terms and obtain the archive through the official access process before importing it. Preserve the required attribution, **“Contains data provided by TGSRTC”**, and do not imply TGSRTC endorsement. Terms and access conditions can change; confirm them at import time.

From `backend/`, after installing dependencies and applying the project migrations:

```powershell
python manage.py import_tgsrtc_gtfs --feed "C:\path\to\authorized-gtfs.zip" --accept-tgsrtc-terms
```

The importer reads GTFS routes, trips, stops, stop times, shapes, calendars and calendar exceptions. Stop order and schedule times are retained; the feed's content hash is used as its version. The command only reads a local archive and does not download data or contact TGSRTC. It verifies the imported static records for use in this application; this is not a real-time validity guarantee.

## APSRTC authorized-feed adapter

No public, documented APSRTC developer API was verified from the accessible official sources during this implementation. The APSRTC integration is therefore an offline JSON-feed adapter, **not an APSRTC API and not a scraper**. Import only a feed you are authorized to access and use. Do not scrape protected reservation systems or bypass access restrictions.

The adapter expects a JSON object with a `services` array. Each service needs `service_id`, `service_name`, `route_id`, `trip_id`, `route_name`, an ordered `stops` list containing at least two records with `id` and `name`, and a `calendar`. Optional stop fields are `locality`, `latitude`, `longitude`, `arrival_time` and `departure_time`; optional service fields are `schedule_id` and `geometry`. The calendar supports ISO `start_date`/`end_date`, weekday integers `0` (Monday) through `6` (Sunday), and ISO-date boolean exceptions.

```powershell
python manage.py import_apsrtc_feed `
  --feed "C:\path\to\authorized-feed.json" `
  --source-url "https://authorized-source.example/feed" `
  --attribution "Attribution required by the source" `
  --confirm-authorized-use
```

The HTTPS source URL and attribution are mandatory. Imported APSRTC services start unverified and are hidden from operators and customers until an authorized staff reviewer reviews the source and verifies the service in Django Admin. A feed's presence or a successful parse is not proof that its source is official or authorized.

## Optional APSRTC community GTFS: reviewed, not imported

The candidate [reclaimchennai/apsrtc dataset](https://github.com/reclaimchennai/apsrtc) declares ODbL 1.0 for the database and DBCL 1.0 for individual contents. Its stated attribution is `reclaim.city — github.com/reclaimchennai/apsrtc` plus upstream sources. Its README describes the data as unofficial and collected from the APSRTC Live Track app; it also says 462 services from [Neo2308/apsrtc-gtfs](https://github.com/Neo2308/apsrtc-gtfs) were merged. The latter repository does not declare a licence in its README or repository metadata. The candidate README reports 5,095 routes, 54,812 trips and 11,156 stops, with observed service-day data through 2026-11-11. Those are maintainer-reported figures, not a local import or independent validation.

**Decision: do not import this candidate yet.** The ODbL/DBCL and attribution are documented by the maintainer, but the upstream app's redistribution/access terms were not established, a merged upstream component has no declared licence, and the candidate feed's current contents and GTFS validation were not independently checked. The project therefore continues to report **“Official APSRTC dataset unavailable.”** No APSRTC community records are loaded, and the above figures must not be interpreted as BusTripAlert database counts. Obtain written confirmation or a source with clear redistribution rights and complete provenance, then review the actual archive's freshness and GTFS validation before importing.

For a future reviewed dataset, `import_apsrtc_community_gtfs` imports a local GTFS ZIP only; it does not fetch or scrape data. It requires the reviewer to supply the source, attribution, exact licence, licence URL, stated data date and freshness note, and explicitly confirm both permitted use and review. These confirmations are operator-provided assertions, not legal verification by the importer. Imported services are marked unverified and cannot be selected until staff review. Reimporting the same archive is idempotent and records a new import attempt/update timestamp.

```powershell
python manage.py import_apsrtc_community_gtfs `
  --feed "C:\path\to\reviewed-community-apsrtc.zip" `
  --source-url "https://dataset.example/source-page" `
  --source-name "Dataset maintainer" `
  --attribution "Attribution exactly as required by the source" `
  --license-name "Exact licence name" `
  --license-url "https://dataset.example/license" `
  --data-as-of "YYYY-MM-DD" `
  --freshness-note "Review of the source date and update history" `
  --confirm-authorized-use `
  --confirm-community-licence
```

The community source remains separate from official and authorized APSRTC feeds. Every visible service from it must retain the disclaimer **“Unofficial community data – not verified or endorsed by APSRTC.”** Do not import realtime samples, driver data or other files from the candidate as part of this GTFS workflow.

## Journey API and safeguards

- `GET /api/v1/operator/rtc-feed-status/?provider=APSRTC&source_type=OFFICIAL` checks the selected source's latest import outcome, source/provenance, record count, last successful update, freshness details and failure/unavailability reason. Access requires an authenticated Operator. Retry in the UI calls this endpoint; it does not just reload the page.
- `GET /api/v1/operator/rtc-services/?provider=TGSRTC&source_type=OFFICIAL&page=1&search=...` (or `APSRTC`) searches the operator's selected provider/source verified local snapshot. `search` is optional; omit/blank it to browse. The response is page-number paginated (10 results per page with `count`, `next`, `previous` and `results`). Search accepts service code/IDs, name, route, source and destination, including partial and spacing-insensitive terms. Access requires an authenticated Operator.
- The service-list API returns `503` if the provider has no active authorized feed or no active verified services. An empty `results` page with `200` means a verified dataset exists but no records matched the current search.
- `POST /api/v1/operator/rtc-journeys/` accepts a selected service ID, operator-entered `journey_date`, `departure_time`, optional `arrival_date`/`arrival_time`, `seat_capacity` and `seat_numbers`.
- `GET /api/v1/journeys/` includes eligible BusTripAlert RTC-linked journeys for customer search. Regular booking and seat-hold rules apply to the BusTripAlert seat layout.
- An RTC-linked journey cannot be edited as a private-bus journey. Operators cannot attach manual GPS updates to it. Its GPS status is `LIVE_GPS_UNAVAILABLE` until a legitimate matching feed is implemented and authorized.
- Private-bus journeys continue using the operator's own active, verified bus and a verified route. They may also configure a journey-specific BusTripAlert seat layout.

No official RTC ticket is issued. Static GTFS stop times must not be presented as live GPS or an ETA. Do not fabricate vehicle positions, fares or seat availability. Synthetic fixtures in automated tests verify parsing, ordering, ownership and safeguards; they do not establish that a real provider feed has been connected, licensed or validated.
