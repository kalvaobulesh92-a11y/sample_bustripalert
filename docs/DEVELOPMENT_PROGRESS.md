# Development progress

Audit update: 2026-12-08

## Implemented and locally tested

- Unified React/Vite and Django/DRF application with SQLite, PostgreSQL, and TLS-configured TiDB database settings.
- Four designated panel accounts via an idempotent secure management command; public customer registration is disabled by default.
- JWT login/refresh, authenticated profile, server-side refresh-token logout/revocation, and backend-authoritative customer/operator/admin/demo routing.
- Demo JWTs are blocked from production APIs; demo sessions use read-only references to explicitly opted-in buses/journeys and separate demo booking/GPS/alert/response tables.
- Public verified journey search now matches operator names and returns ordered stops, available BusTripAlert seats, and GPS freshness timestamps where available.
- Customer booking, seat hold, simulated payment, active-journey summary, alerts, pause/resume/cancel responses, profile preferences, and support tickets.
- Backend owner checks for customer records and operator buses, journeys, and GPS submissions.
- Verified route/stop data handling, fresh/stale GPS checks, idempotent simulated protection events, Django Admin model registration.
- Local production-build, unit, migration, CORS preflight, and live local auth/health smoke checks. Current results: [TEST_REPORT.md](./TEST_REPORT.md).
- Local Vite proxy configuration now exists as an ignored `frontend/.env` copied from its safe example; registration API requests reach Django instead of Vite.
- Public informational pages and navigation are integrated. Optional customer registration matches the phone/password-confirmation contract and remains disabled unless enabled in both backend and frontend configuration.
- Customer booking detail is available through an owner-scoped API and page; cross-customer access is covered by a regression test.
- Confirmed simulated-paid bookings now expose a signed QR payload. Operators can list bookings for their own journeys and validate ticket payloads only for their own fleet.
- Operators can now update/delete eligible buses and edit/delete future journeys through owner-scoped detail routes; active booking seat inventory is protected. Operator bookings and ticket validation are also scoped to their fleet.
- Operators can create journeys using either their own active, verified private bus or an imported, verified APSRTC/TGSRTC service. RTC journeys keep provider provenance and ordered stop/schedule data while using a separate BusTripAlert date/time and seat inventory. Importers require explicit authorization/terms confirmation; APSRTC imports remain unverified until staff review.
- Admin role has a tested aggregate-only dashboard API; record CRUD remains in staff-authorized Django Admin, with no custom audit-log workflow.
- The customer assistant offers optional browser speech-to-text and read-aloud for journey search, plus plain-text fallback. Speech and microphone behavior still needs browser/device validation; no AI travel guidance is generated.
- Authenticated navigation includes a toggleable mobile menu, visible keyboard focus styling, and reduced-motion handling.
- TiDB environment variables select Django's MySQL backend, require a valid CA certificate file, and are mutually exclusive with `DATABASE_URL`. No live cluster connection has been tested.

## Partially implemented

- Operator workflows cover bus registration, seat inventory/capacity management, own future journey schedule edits, eligible record deletion, own booking visibility, and ticket validation. There is still no operator GPS status console or complete route-planning workflow.
- Customer booking uses seat selection from a list; there is no visual seat layout, and QR validation currently accepts scanned payload text rather than using a built-in camera scanner.
- Protection event generation is synchronous when GPS updates arrive. There is no durable asynchronous queue or scheduled reminder worker.
- Customer active journey/tracking includes a simulated demo marker when the designated customer has a linked demo booking; it is not live GPS. No live GPS provider or production map marker is connected.
- Django Admin provides registered model management and the React admin screen shows aggregate operational counts; there is no full React CRUD/reporting suite or dedicated audit-log workflow.
- Support requests can be submitted and reviewed in Django Admin; no complete assignment/reply workflow exists.
- Internal demo controls support bus-number search, explicit journey selection, route/stops display, geometry-based simulated progression, and customer-visible demo alerts/responses. Source bus/journey records are read-only; existing rows default to ineligible. No live feed or production booking/GPS mutation is involved. See [DEMO_WORKFLOW.md](./DEMO_WORKFLOW.md).
- No real APSRTC/TGSRTC feed or live-vehicle provider has been connected or validated. Static schedule data is not live GPS; the live status remains `LIVE_GPS_UNAVAILABLE`. See [RTC integration documentation](RTC_INTEGRATION.md).

## Externally blocked or not verified

- RTC feed import and journey workflows are implemented, but operational use still requires authorized, current provider data. No actual feed import or remote provider connection was verified.
- Live GPS requires authorized devices or a provider integration.
- Real call/SMS/payment providers are intentionally not configured; simulation remains the only behavior.
- Production deployment needs the user's Vercel/Render accounts, persistent PostgreSQL service, production environment variables, and live health checks.
- WebSockets require supported persistent hosting/shared infrastructure; polling is the implemented fallback.
- Browser speech recognition, microphone permission flows, mobile visual behavior, and full browser E2E require browser automation/manual device validation.
