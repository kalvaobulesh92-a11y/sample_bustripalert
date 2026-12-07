# Historical testing report

This report records an earlier run on 2026-11-11 and predates the bus-number-based demo workflow. It is retained as historical evidence only. For current test results and database state, see [TEST_REPORT.md](./TEST_REPORT.md).

Validation run: 2026-11-11.

## Backend

Commands run from `backend/`:

```powershell
python manage.py test
python manage.py check
python manage.py makemigrations --check --dry-run
```

Results:

- **96 Django tests passed.**
- Django system check: no issues.
- Migration drift check: no changes detected.
- Tests ran using Django's temporary test database. The configured application database was not migrated, reset, or deleted.
- The `create_panel_users` tests verify the four roles, Django password hashing, correct active/staff/superuser flags, successful role-bearing JWT login, idempotent reruns, and refusal to modify a reserved username with the wrong role.
- Authentication tests verify registration is denied by default, customer-only role assignment when enabled in tests, invalid credentials, backend profile role, protected anonymous access, refresh-token revocation, and that demo JWTs cannot use production APIs.
- Database settings tests cover TiDB MySQL configuration and TLS CA-path validation without connecting to a live database.
- RTC tests cover both provider adapters, optional all-service listing, case-insensitive spacing-tolerant search across identifiers/names/routes/endpoints, page-number pagination, missing-feed `503` versus no-match empty results, authorized local import parsing/attribution, APSRTC community GTFS fixture import rights-confirmation, source separation, unverified status and idempotency, stop and shape ordering, malformed-feed retry, BusTripAlert journey date/seat configuration, duplicate creation prevention, customer bookings, operator ownership, ticket validation, manual GPS denial and explicit live-status handling.
- Journey search tests cover operator-name matching and result metadata, including ordered stops, live GPS freshness timestamps and remaining BusTripAlert seats. Protection tests cover pausing/resuming reminders and preventing resume after cancellation. Demo tests verify role checks, owner isolation, and separation from production journeys.
- Newly generated application migrations passed drift checks. They were not applied to the configured application database.

The provisioning command was not run against the application database because it requires the user's unique email addresses and passwords.

## Frontend

Commands run from `frontend/`:

```powershell
npm test
npm run lint
npm run build
```

Results:

- **25 Vitest tests passed** in 1 test file.
- ESLint passed.
- Vite production build passed.
- Tests cover customer/operator/admin/demo login titles, backend-role-based routing, wrong-panel redirects, registration UI closure, session revalidation, logout, existing booking/operator workflows, private/RTC operator journey creation, automatic RTC provider loading, pagination without a search term, retryable unavailable-data state, demo control, mobile navigation, and text fallback for unsupported browser speech.

## Not verified

- No browser end-to-end run, live PostgreSQL/TiDB test, Vercel/Render deployment, or production login was performed.
- The admin API is read-only; CRUD is handled by staff-authorized Django Admin. Demo scenarios are isolated labels/notes only and do not simulate production journeys.
- No real APSRTC/TGSRTC feed or authorized live-GPS provider was connected or verified. The reviewed community APSRTC candidate was not imported because its upstream app access/redistribution terms and a merged upstream dataset's licence were not established. Maps, browser microphone permissions/speech quality, camera QR scanning, external queue/scheduler, real calls/SMS, and actual payments are not connected.
- The configured SQLite database contains zero APSRTC/TGSRTC feeds and zero services; no provider data was added during testing.
