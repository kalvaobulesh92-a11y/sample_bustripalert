# BusTripAlert

BusTripAlert is a journey-protection platform foundation for finding eligible bus journeys, managing bookings, and surfacing tracking and passenger-alert status. It deliberately shows no bus, route, availability, GPS, or provider data unless it is supplied by the backend.

## Stack

- React, Vite, React Router, Axios
- Django REST Framework and JWT
- SQLite for local development; PostgreSQL via `DATABASE_URL` or TiDB Cloud via TLS-verified `TIDB_*` settings
- Leaflet/OpenStreetMap maps display published route geometry only; no live GPS location is fabricated

## Local development

1. Copy `.env.example` to `.env` at the repository root if you need to customize Django settings. `frontend/.env.development` selects the local API automatically; no source edits are needed to switch environments.
2. From `backend/`, create/activate a virtual environment and install dependencies with `python -m pip install -r requirements.txt`. In PowerShell, set `$env:DJANGO_USE_SQLITE="true"` for local SQLite, then apply migrations with `python manage.py migrate`.
3. Create the four designated accounts with `python manage.py create_panel_users` (details below), then start Django with `python manage.py runserver 127.0.0.1:8000`.
4. From `frontend/`, run `npm install` and `npm run dev`. Open `http://localhost:5173`. Vite routes unknown paths to React in development; `frontend/.env.production` selects the Render API during production builds, and `frontend/vercel.json` provides SPA fallback routing on Vercel.

For TiDB Cloud instead of SQLite, set `TIDB_HOST`, `TIDB_PORT`, `TIDB_USER`, `TIDB_PASSWORD`, `TIDB_DATABASE`, and an absolute existing CA certificate path in the ignored root `.env`. TiDB settings require CA-verified TLS and cannot be combined with `DATABASE_URL`. Blank `.env.example` values are placeholders, not usable credentials. See [database setup](docs/DATABASE_SETUP.md).

### Panel login and dashboard URLs

| Panel | Login | Dashboard |
|---|---|---|
| Customer | `/login?role=customer` | `/customer/dashboard` |
| Operator | `/login?role=operator` | `/operator/dashboard` |
| Admin | `/login?role=admin` | `/admin/dashboard` |
| Internal Demo | `/internal/login` | `/internal/demo-control` |

The role query parameter selects the login-page title only. After login, the frontend gets the role from the authenticated `/api/v1/auth/me/` response and routes to that role's dashboard. Opening a different panel while signed in redirects to the dashboard for the authenticated role. The internal demo login is not linked from public navigation.

### Initial accounts and passwords

Run this command from `backend/` after migrations:

```powershell
python manage.py create_panel_users
```

It creates only missing designated accounts and does not reset existing passwords, overwrite profile fields, or delete database records. It ensures the designated admin has the RTC-service review permissions needed for imported-feed verification. The fixed usernames are:

| Panel | Username |
|---|---|
| Customer | `bus_customer` |
| Operator | `bus_operator` |
| Admin | `bus_admin` |
| Internal Demo | `bus_demo` |

For each new account, set a unique email using `BUS_CUSTOMER_EMAIL`, `BUS_OPERATOR_EMAIL`, `BUS_ADMIN_EMAIL`, and `BUS_DEMO_EMAIL`, or enter it when prompted. The command securely prompts twice for each new password (input is not echoed), validates it using Django's password validators, and stores only Django's password hash. Existing designated accounts are checked for the expected role, active/staff flags, and required fields; mismatches stop setup for manual review. The admin account is staff but is never made a superuser automatically.

Public registration is disabled by default (`PUBLIC_REGISTRATION_ENABLED=false` in the backend and `VITE_PUBLIC_REGISTRATION_ENABLED=false` in the frontend). This keeps the initial public setup restricted to the designated accounts. If customer registration is intentionally re-enabled later, set both flags to `true`; the backend still assigns the customer role and rejects role selection. Do not enable public operator or admin registration.

The first release is intentionally not seeded with fictional journeys. Journey search will be empty until authorized users enter verified data. The admin panel provides role-gated read-only operational counts; record review and management remain in staff-authorized Django Admin.

The internal demo panel searches paginated active, verified private buses owned by active operators and shows only buses with at least one eligible journey. Staff with Django model permissions can explicitly manage bus active/verification/demo eligibility and journey status/route verification/demo eligibility; eligibility is never enabled automatically. The panel includes a diagnostic retry that calls the backend eligibility and bus-list APIs, explaining missing, inactive, unverified, non-enabled, past, or route-invalid records. The selected production bus, journey, route, and stops are read-only references. Demo bookings, simulated GPS updates, alerts, and passenger responses are stored in separate sandbox tables and never change production bookings, journey status, GPS, or outbound notifications. `BUS_TRIP_DEMO_CUSTOMER_USERNAME` must name the intended existing active customer; the backend does not choose an arbitrary production customer. The actual local database has one active verified demo-enabled bus, but its only private journey is past-dated and not demo-enabled, and the default designated customer account is absent, so no demo booking is currently eligible. See [the demo workflow and current eligibility details](docs/DEMO_WORKFLOW.md).

### Operator journeys and RTC services

At `/operator/journeys/new`, an operator can create a journey using an active, verified private bus or select a service from an imported, verified APSRTC/TGSRTC data feed. RTC journeys retain the provider's source, attribution, route, ordered stops, published schedule and available geometry. The operator sets the separate BusTripAlert journey date/times and seat layout. No RTC seat availability, fares, official tickets, bus ownership or schedule changes are represented.

The repository includes an offline TGSRTC GTFS importer and an explicitly authorized APSRTC JSON-feed adapter. The Hyderabad geography dataset is a static, source-attributed TGSRTC GTFS subset, but no RTC service feed has been imported into the separate APSRTC/TGSRTC journey-service tables and no live GPS source is connected. The static route dataset is not live GPS; APSRTC search is not an official API. See [RTC integration and data-use instructions](docs/RTC_INTEGRATION.md) before importing any provider data.

### Hyderabad locations, routes, and maps

The project includes a source-attributed Hyderabad-area subset of 50 distinct TGSRTC published GTFS route records, 584 unique coordinate-bearing stops, 1,499 ordered route-stop records, and route geometry for all 50 selected routes. These records are structurally validated against a licensed mirror of a TGSRTC Open Data snapshot dated 2026-09-25; they are **not field-surveyed** and may be stale. No route distances or durations are inferred. The source subset excludes the mirror's `tgc-*` community-added records. See [dataset provenance, terms, and limitations](backend/data/DATASET_README.md).

From `backend/`, validate without database changes, then apply migrations and import idempotently:

```powershell
python manage.py validate_hyderabad_routes
python manage.py migrate
python manage.py import_hyderabad_routes
```

The import updates only matching `TGSRTC:` stops/routes and its own import-status row; it preserves unrelated database records. The API reports file/import counts, source date, attribution, and the last successful import at `/api/v1/hyderabad-dataset/status/`. Verified stop/route list and route-detail endpoints expose paginated locations, directional route matching, ordered stops, and static geometry. Operators must select source and destination before choosing a matching private route; customer journey cards can display its published map. OpenStreetMap tiles require attribution and follow the [tile usage policy](https://operations.osmfoundation.org/policies/tiles/).

The dataset does not provide authorized live GPS. Existing manual operator coordinate reports are labelled as operator-reported, not provider-verified or live; route geometry is never presented as a vehicle position. No authorized vehicle identifier mapping or real GPS feed is configured.

Use `scripts/start-local.ps1` for a Windows setup helper, or follow the commands in [LOCAL_SETUP.md](docs/LOCAL_SETUP.md). Copy both `.env.example` files before startup and do not commit populated environment files.

The backend loads `.env` from the repository root and `backend/.env`; existing process environment variables take precedence. `DJANGO_ENV=production` requires `DJANGO_DEBUG=false` and a private `DJANGO_SECRET_KEY` of at least 50 characters. Production startup fails closed if the key is missing or too short.

## Checks

- Backend: `python manage.py check` and `python manage.py test`
- Frontend: `npm run lint`, `npm run test`, and `npm run build`

## Deployment

See [deployment documentation](docs/RENDER_DEPLOYMENT.md) and [Vercel instructions](docs/VERCEL_DEPLOYMENT.md). Deployment is not performed by this repository setup; supply your own hosting accounts, domain, environment variables, and persistent PostgreSQL service. Free-tier services may sleep or have storage limits.

See [environment variables](docs/ENVIRONMENT_VARIABLES.md) and [live updates/task strategy](docs/LIVE_UPDATES_AND_TASKS.md). Notifications use polling; WebSockets and external schedulers are optional extensions that require additional infrastructure.

## Security and current boundaries

This repository is an implementation in progress, not a claim that every requirement in the supplied master specification is complete. RTC import adapters are implemented, but no real provider feed has been imported or independently verified; no live GPS provider/device, payment, telephone or SMS service is connected. Any communication/payment feature must remain explicitly simulated until an authorized provider is configured.

The public home and informational pages, verified journey search (including operator identity and RTC schedule details where available), private customer dashboard and booking detail, signed QR tickets with operator-scoped validation, private and RTC-linked operator journey entry, local payment simulation, private-journey operator-reported coordinate ingestion and owner-scoped tracking history, GPS-triggered simulated boarding/destination alerts, pausable/resumable passenger responses, browser-based speech-to-text search with text fallback, and customer support submission are implemented foundations. Public customer registration is disabled by default and can only create customer accounts when explicitly enabled. Customer and operator resource access is backend-scoped. Demo JWTs are rejected by production APIs; demo movement and customer responses use isolated records while production bus/journey metadata is read-only. Admin reporting and management use backend counts plus staff-authorized Django Admin. Published static route maps are available for the imported dataset; operator-reported GPS is not provider-verified live GPS, and live RTC integrations, real telephony/SMS/payment providers, and additional external integrations remain incomplete. Demo route progression is simulated only and must not be presented as live GPS. See [the test and implementation status](docs/TEST_REPORT.md).
