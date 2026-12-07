# Requirement traceability

| Requirement | Status | Evidence / limitation |
|---|---|---|
| React/Vite and Django/DRF unified application | Verified foundation | Frontend tests/lint/build and Django checks pass |
| SQLite, PostgreSQL and TiDB database configuration | Configured, external connections unverified | SQLite tests pass; PostgreSQL uses `DATABASE_URL`; TiDB uses required `TIDB_*` settings with absolute CA-verified TLS; no live external database test performed |
| Public home, About, How It Works, Contact, policy information, login and verified journey search | Implemented; key routes unit-tested | Public navigation exposes customer login only; registration is closed by default |
| Customer registration fields | Implemented, disabled by default | UI/API can be re-enabled together; backend assigns customer role and rejects role selection |
| Four designated initial panel accounts | Implemented and tested | Idempotent `create_panel_users` command prompts securely, hashes passwords, validates required fields, and never creates a superuser |
| Customer auth, profile, access/refresh JWT | Verified with regression coverage | Backend login/profile/refresh tests; app revalidates `/auth/me/` before protected route rendering |
| Logout and token expiration | Verified for refresh revocation | Logout blacklists the caller's refresh token; browser interceptor refreshes or clears local session |
| Role-specific customer/operator/admin/demo routing | Implemented and unit-tested | Roles derive from `/auth/me/`; panel query parameters only select login title |
| Demo isolation from production APIs | Implemented and tested | Internal demo JWTs are role-gated and owner-scoped; production Bus/Journey/Route records are read-only references with explicit staff opt-in; demo bookings, GPS, alerts, and responses are separate records |
| Anonymous access to private pages | Verified denial | React routes redirect to login; private APIs require authentication and/or role |
| Customer booking list, detail, support, alert and response isolation | Verified for tested endpoints | Owner-scoped querysets; booking detail and mutations return 404 for another customer's ID |
| Operator private-bus journey creation | Implemented and tested | Uses an owned active verified bus, verified route, manually chosen times and a BusTripAlert seat layout |
| APSRTC/TGSRTC-linked journey creation | Implemented for imported local feed snapshots; real data not verified | Separate provider adapters, operator search/review/create workflow, ordered stops, schedule/route provenance, manual BusTripAlert journey date/times/seats and duplicate/ownership checks |
| TGSRTC GTFS source and attribution | Importer implemented; real feed not imported | Local GTFS archive parser; explicit terms confirmation; attribution retained. Static data only; no live GPS |
| APSRTC source access | Not verified | No documented public API verified; only an authorized local JSON-feed adapter, with services unverified until staff review |
| RTC live vehicle matching | Not connected | No live provider feed. Statuses distinguish not selected, unavailable, unmatched, stale and fresh candidate input; no live GPS claim |
| Admin dashboard and Django Admin | Partial | Admin-only API returns aggregate operational counts; record management remains in staff-authorized Django Admin; no custom audit-log workflow |
| Search by source, destination, date, bus, RTC service and operator | Implemented | API filters source, destination, date, registration, bus/fleet, RTC identifiers, route and operator; results include verified ordered stops, seat inventory and GPS freshness metadata |
| RTC provider data provenance and limitations | Documented | [RTC integration guide](RTC_INTEGRATION.md) records official source, attribution, authorized access and non-claims |
| Seat selection and booking | Partial | Seat hold and API seat inventory exist; frontend uses a seat dropdown, not a visual seat layout |
| Payment | Simulated only | Clearly labelled simulator; no money or payment provider |
| Active journey and notifications | Partial | Owner-scoped production booking/alert views and polling exist; customer demo tracking and alerts are separately scoped and clearly simulated; no live map/WebSocket |
| GPS, freshness and simulated alerts | Partial | Authorized operator event ingestion, stale suppression and idempotent simulated stages are tested; the internal demo advances over stored geometry but writes only demo GPS/events; no hardware/provider integration or independent background worker |
| QR ticket rendering and validation | Implemented and locally tested | Signed QR payload is returned only for confirmed simulated-paid bookings; operator validation is scoped to the operator's own fleet |
| Voice search and real calls/SMS | Partial / simulated only | Browser speech-to-text and optional read-aloud use the device/browser APIs with text fallback; no AI guidance or real call/SMS provider |
| Support and complaints | Partial | Customer-owned submission/history and Django Admin review exist; no assignment/response workflow in React |
| Internal demo control dashboard | Implemented for isolated route simulations | Registration-number search, explicit bus/journey selection, route map, start/stop/pause/resume/end controls, isolated demo booking/GPS/alerts/responses, and customer-panel visibility are tested; existing rows default ineligible and no real GPS or external alerts are sent |
| Vercel and Render deployment | Configured, not deployed | Deployment configuration/docs exist; no live service or production health check was available |
| Browser end-to-end/mobile visual test | Not verified | Vitest route/unit tests run; no Playwright suite or browser visual run is configured |
| Public/operator/customer/admin/demo URL aliases | Implemented and unit-tested | Customer/operator/admin/demo routes are backend-role guarded; admin summary and demo scenario workflows are mounted |

Status distinguishes implemented code from locally verified behavior. Missing or externally blocked integrations are not represented as working features.
