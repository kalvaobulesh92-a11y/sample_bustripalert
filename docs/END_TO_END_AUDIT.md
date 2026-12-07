# BusTripAlert end-to-end audit

Audit date: 2026-12-08

## Outcome

The existing repository is a runnable Django/React application foundation, but it does not meet the full product acceptance criteria. The Django registration route is correctly mounted. The reported local 404 was traced to a missing `frontend/.env`: without `VITE_DEV_PROXY_TARGET`, Vite did not proxy `/api/v1/` requests to Django. Copying the ignored local file from `frontend/.env.example` fixed the proxy; a Vite-proxied empty registration returned the expected HTTP 400 validation response, and a valid registration returned HTTP 201 in the live API smoke test. This update adds an isolated bus-number-based demo flow; it does not claim live GPS or complete the broader product specification.

The audit corrected authentication boundaries, role-based frontend routing, customer-only API access, refresh-token logout, and regressions around user-specific resources. It did not implement missing integrations or claim a production deployment.

## Repository areas inspected

- Django settings, root URL configuration, authentication, serializers, permissions, models, migrations, admin registrations, API views, and service code across all installed domain apps.
- React routes, authentication forms, dashboards, customer workflows, API client, Vite configuration, and existing unit tests.
- Environment examples, deployment configuration, setup/API documentation, and existing test/audit reports.

## Panel and page route audit

The route table is defined in `frontend/src/App.jsx`; public informational components are in `frontend/src/pages/PublicPages.jsx`, and route maps are in `frontend/src/RouteMap.jsx`. React role checks are UX boundaries; the APIs listed in [API_DOCUMENTATION.md](API_DOCUMENTATION.md) enforce backend permissions and ownership.

| Panel | Pages/routes | Backend/API coverage and current boundary |
|---|---|---|
| Public | `/`, `/about`, `/how-it-works`, `/contact`, `/privacy`, `/terms`, `/search`, `/login`, `/internal/login`, `/register` | Public information and verified journey search; login role comes from authenticated profile, not query string. Registration is closed by default and customer-only when explicitly enabled. |
| Customer | `/customer/dashboard`, `/customer/search`, `/customer/bookings`, `/customer/bookings/:bookingId`, `/customer/active-journey`, `/customer/tracking`, `/customer/notifications`, `/customer/assistant`, `/customer/support`, `/customer/profile`; legacy aliases `/bookings`, `/journey`, `/notifications`, `/support`, `/profile` | Booking/profile/support/alerts are customer-scoped. Tracking includes explicitly simulated demo activity for the designated customer; no authorized live GPS provider is configured. Browser speech is optional and was not verified on real devices. |
| Operator | `/operator/dashboard`, `/operator/buses`, `/operator/buses/:busId`, `/operator/journeys`, `/operator/journeys/new`, `/operator/journeys/:journeyId`, `/operator/bookings`, `/operator/tracking`, `/operator/profile` | Bus/journey/booking/GPS API operations are operator-scoped. Journey creation supports eligible private routes and RTC-linked journeys from authorized local feeds. The GPS page is an explicit unavailable state; ingestion API exists. |
| Admin | `/admin/dashboard` and `/admin/*` | React dashboard is aggregate/read-only; staff-authorized Django Admin provides record management, including the two opt-in demo eligibility flags. No custom React CRUD/audit-log console exists. |
| Internal Demo | `/internal/login`, `/internal/demo-control`, `/internal/*` | Internal-demo-role-only dashboard. Bus/journey metadata is read-only and requires explicit staff opt-in; demo GPS/booking/alert/response state is isolated. The current local DB has no eligible future journey. |

Page-level visual browser/E2E validation was not run; route behavior is covered by the Vitest suite. The API endpoint inventory and permission classes are documented separately in [API_DOCUMENTATION.md](API_DOCUMENTATION.md).

## Fixed and regression-tested

1. `/api/v1/auth/me/` inherited `IsAuthenticatedOrReadOnly`, allowing anonymous safe-method requests to reach a serializer with `AnonymousUser`. It now explicitly requires authentication.
2. The frontend treated `sessionStorage.user` as authorization and rendered role pages before checking the backend. On startup it now fetches `/auth/me/`, waits before rendering protected routes, and uses that response as the role source.
3. Anonymous navigation showed private customer links, `/` did not route logged-in users to their role dashboard, and customer-only pages were not role-gated. Navigation is now public/customer/operator/admin-specific; visitors are sent to login for protected pages, and mismatched roles are redirected to their own dashboard.
4. A customer dashboard was missing. A protected customer landing dashboard now shows only the authenticated customer's bookings.
5. Logout only erased browser storage, leaving the refresh token usable. An authenticated logout endpoint now blacklists only a refresh token belonging to the caller; the browser clears local tokens and reports server revocation failures.
6. Customer booking, alert, response, and support APIs now require the customer role in addition to object ownership. Added regression tests for cross-customer booking mutation, alert history isolation, support ownership, operator-vs-customer APIs, cross-operator journey creation/GPS, and operator journey listing.
7. Removed the unused duplicate nested dashboard/history component declarations from the journey search component.
8. Added public home, About, How It Works, Contact, and policy-information pages with public navigation, separate from private customer/operator/admin navigation.
9. Updated registration to collect a full name, country-code phone number, password confirmation, and preferred voice language, matching the backend registration serializer.
10. Added customer/operator/admin route-family aliases and explicit unavailable states for unimplemented assistant, operator GPS console, and admin management UI. The internal demo role has a separate guarded dashboard; demo state is not exposed through production APIs.
11. Added an owner-scoped booking detail API and customer booking-detail page; regression tests verify a different customer receives 404.
12. Added signed QR payloads for confirmed simulated-paid bookings, an operator booking list scoped to owned journeys, and a ticket-validation API that verifies both the signature and the stored booking against the operator's fleet.
13. Added tenant-scoped operator journey detail/update/delete operations and exposed the workflow in the UI. Added inventory protection for active booking seats and fixed bus deletion so eligible buses are actually removed.

## Verified workflows and boundaries

- Registration uses the mounted public customer registration endpoint, hashes passwords, rejects exact duplicate username/email values, and does not permit role selection.
- Public informational pages and anonymous verified journey search do not render private dashboard/navigation links. Registration now sends the required country-code phone number and other required account fields.
- Login returns signed JWTs; `/auth/me/` returns the backend role; access-token refresh remains supported; logout blacklists the matching refresh token.
- Public journey discovery exposes verified records only. Current search supports source, destination, date, bus registration/name/fleet, and route text.
- Customer booking, payment simulation, cancel, alert history, responses, and support are scoped by the authenticated customer. Payment and communication remain simulated; no money, calls, or SMS are sent.
- Operator bus/journey and GPS operations are scoped to the authenticated operator. Operator registration is not public; authorized administrators must provision operator accounts.
- Internal demo controls require an internal-demo role and owner-scoped sessions. Bus/journey/route records are read-only references and must be explicitly opted in by staff; demo bookings, GPS, alert events, and responses use separate tables.
- The designated customer can view only their own demo bookings through separate customer-scoped APIs. Customer demo responses update only the sandbox booking and never the production booking-response service.
- Demo eligibility is explicitly opt-in for both a verified active bus and an upcoming/running private journey. The current single local journey is past-dated and remains ineligible; no bus number or demo result is fabricated.
- Operators can list their bookings without passenger contact details and validate only tickets tied to their own buses. Bus seat inventory updates preserve seats held by active bookings; journey deletion is blocked when booking/GPS history exists.
- Customer booking details are retrieved through an owner-scoped API; modifying another customer's booking ID returns 404.
- A QR payload is emitted only for confirmed bookings with simulated payment. Operators can validate it only for their own journeys; the QR image is not treated as proof without a current database record.
- Django Admin is model-registered and governed by Django staff/model permissions. The React admin page is explicitly incomplete.
- Local SQLite, configurable PostgreSQL, Vite proxy, Render/Vercel configuration, and health endpoint exist. No live deployment was run.

## Incomplete or externally blocked

- No React admin management or audit-log workflow. The internal demo-control dashboard is implemented, but requires staff to explicitly mark an eligible verified bus and private journey.
- No visual seat-map layout, camera-based QR scanner, or generalized route-planning/editing workflow. The new RTC create flow displays imported ordered stops and schedules for review.
- Offline TGSRTC GTFS and authorized APSRTC JSON import adapters plus the operator RTC-linked journey flow exist. No actual provider feed has been imported or independently verified, and no live RTC/GPS connection exists.
- No real GPS-device integration or live GPS map. The internal demo map moves a clearly labelled simulated marker over stored route geometry only.
- No AI voice assistant or tested browser microphone/speech workflow.
- Alert creation is synchronous on GPS ingestion; no durable queue, scheduled reminder worker, or production scheduler is configured.
- No WebSocket service; polling is the current fallback.
- No Playwright/browser E2E suite is configured, and no visual cross-device browser run was performed.
- No live Vercel/Render deployment, PostgreSQL service, external account, or provider credentials were available for verification.
- Search results are empty until verified stops/routes/buses/journeys are entered by authorized staff.

## Security notes

- Anonymous registration cannot assign privileged roles; role state is read from the authenticated backend profile.
- Booking, support, alert, response, bus, journey, and GPS object access is enforced by backend querysets/serializers/permissions, not only frontend filtering.
- JWTs are held in `sessionStorage`; this is not HttpOnly-cookie storage and remains exposed to same-origin script execution. A broader XSS/browser security review and production browser test remain advisable.
- Django production secret/HTTPS/host checks remain strict; deployment has not been claimed.

## Follow-up implementation

Subsequent work added a customer search page with optional browser speech-to-text/read-aloud and text fallback; keyboard focus styling, reduced-motion handling, and an expandable mobile navigation; operator-name matching and richer public journey results; explicit pause/resume reminder state; a read-only role-gated admin dashboard; and the internal demo workflow. The demo searches opt-in buses by registration number, requires explicit journey selection, advances a simulated location along stored route geometry, and creates isolated demo booking/alert/response records. Backend/frontend regression tests cover these changes. The admin panel still delegates record management to Django Admin, speech/microphone behavior was not verified in a real browser, and no deployment or provider integration was performed. See [the demo runbook](DEMO_WORKFLOW.md).
