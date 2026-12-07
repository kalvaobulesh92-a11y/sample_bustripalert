# Test report

Latest local validation: 2026-12-08.

## Automated checks

- Backend: **129 Django tests passed**.
- `python manage.py check`: no issues.
- `python manage.py makemigrations --check --dry-run`: no migration drift.
- `python manage.py validate_hyderabad_routes`: valid dataset with **584 locations, 50 routes, 1,499 ordered route stops, and 50 geometries**.
- Frontend: **31 Vitest tests passed**.
- `npm run lint`: passed.
- `npm run build`: passed; Leaflet route map remains a lazy-loaded chunk.

The demo tests cover bus-number/name search, backend pagination, explicit bus/journey eligibility, invalid bus/operator/creator relationships, route/stop/geometry validation, eligibility diagnostics, admin eligibility controls, creation of a separate demo booking, simulation movement over stored route geometry, start/next/previous/pause/resume/end controls, customer visibility and response scoping, authentication, and proof that demo tracking does not mutate production bookings, journey status, GPS updates, or alert events. Frontend tests cover selecting a bus and journey, empty/error/retry states, backend pagination, isolated demo session creation, and customer tracking/responses through the demo-only API.

Existing authentication, bookings, operator, RTC, route-dataset, GPS, alert, and customer isolation tests also passed. No existing tests were removed.

## Database and data preservation

The configured local database is SQLite. The additive migrations (`fleet.0002`, `journeys.0004`, and `internal_demo.0002`–`0003`) were applied with `python manage.py migrate --noinput`; no reset or destructive migration was run. Counts: **4 users, 1 bus, 1 journey, 1 pre-existing legacy illustrative scenario, 0 demo bookings, and 0 demo GPS updates**. No database rows were changed for this fix.

The local bus is active, verified, demo-enabled, and owned by an active operator. Its only journey is a verified private journey with 33 ordered stops and 1,711 route-geometry points, but it is scheduled in the past and is not demo-enabled. The API correctly returns zero eligible buses and reports both blockers; it will remain empty until a future eligible private journey is created through the normal workflow and explicitly reviewed in Django Admin. The configured default designated customer `bus_customer` is absent locally, so `BUS_TRIP_DEMO_CUSTOMER_USERNAME` must be set to the intended active customer account before demo booking creation. No sample bus/journey was created or enabled.

The existing Hyderabad route dataset was not modified by this task. Its JSON validation passed above. RTC service tables still have no verified live provider connection; APSRTC/TGSRTC data limitations are unchanged.

## Not verified

- No live browser/E2E run or real mobile visual test was performed.
- No live OpenStreetMap tile availability, PostgreSQL/TiDB connection, or deployment was tested.
- Demo coordinates are simulated from stored route geometry and are never live GPS. No physical vehicle matching, ETA, fare, official RTC ticket, external SMS, voice call, or payment behavior is claimed.
