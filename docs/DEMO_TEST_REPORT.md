# Internal demo test report

## Scope

The test suites cover role authorization, owner/customer scoping, eligible bus
and journey filters, normalized bus search, route geometry validation,
isolated booking creation, gradual route movement, stop selection and ordering,
distance-based interpolation, pause/resume/end/cancel/failure transitions,
destination thresholds between stops, lifecycle idempotency, simulated
call/SMS state, customer voice-language selection, support-request status,
passenger responses, and protection of production booking/GPS/alert data.

The frontend suite covers demo login routing, eligible bus and journey
selection, selected passenger stops, isolated scenario submission, customer
tracking, route-map progress and stop markers, configurable movement speed,
simulated call transitions, communication/support/lifecycle display, and
demo-only response submission.

## Local verification (2026-12-09)

Run from `backend/` with the development SQLite override:

```powershell
$env:DJANGO_USE_SQLITE = "true"
python manage.py test
python manage.py check
python manage.py makemigrations --check --dry-run
```

Run from `frontend/`:

```powershell
npm test
npm run lint
npm run build
```

Results:

- Backend: **139 Django tests passed**.
- `python manage.py check`: no issues.
- `python manage.py makemigrations --check --dry-run`: no migration changes
  detected.
- Frontend: **32 Vitest tests passed**.
- `npm run lint`: passed.
- `npm run build`: passed.
- `git diff --check`: passed.

## End-to-end limitation

The requested 36-step Admin-to-customer workflow was **not** executed as a
browser end-to-end test. No Playwright end-to-end suite is configured, and the
local data documented in `DEMO_WORKFLOW.md` has no eligible future demo journey
and lacks the default designated demo customer. Do not report the complete
workflow as successful until eligible data is reviewed and the workflow is
actually run.

No live TiDB/PostgreSQL connection, external GPS, phone call, SMS, payment, or
deployment was tested. All demo movement and communications are simulated.
