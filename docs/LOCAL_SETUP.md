# Local setup

Requirements: Python 3.12+, Node.js 20+, and npm.

1. From the repository root, copy `.env.example` to `.env`. Local defaults are `DJANGO_ENV=development` and `DJANGO_DEBUG=true`. Set `DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1` and local CORS/CSRF origins. Omit all database URL/TiDB settings to use SQLite. To use TiDB Cloud, set all `TIDB_*` values and the absolute path to the downloaded CA certificate in `CA_PATH`; do not commit `.env`.
2. In `backend/`, run `python -m venv .venv`, activate it, and run `python -m pip install -r requirements.txt`.
3. Run `python manage.py migrate`, then `python manage.py create_panel_users`. This command prompts for unique email addresses and securely prompts (without echo) for each new account's password twice. It creates the designated `bus_customer`, `bus_operator`, `bus_admin`, and `bus_demo` accounts; it does not create a superuser or delete existing data.
4. Start Django with `python manage.py runserver 127.0.0.1:8000`.
5. In `frontend/`, run `npm install` and `npm run dev`.
6. Open the Vite URL, normally `http://localhost:5173`. Vite serves React routes directly; `frontend/vercel.json` rewrites production client routes to the app entry point.
7. Use the panel URLs in the repository README. Search remains empty until verified journey data is available. Public registration is disabled by default.

## Importing RTC service data

Do not import data unless its access and use are authorized. TGSRTC feed access is through the process described on its [official open-data page](https://www.tgsrtc.telangana.gov.in/open-data); review current terms and attribution before importing. APSRTC support is only an offline JSON adapter for a feed you are independently authorized to use; it is not an official APSRTC API.

From `backend/`, a TGSRTC GTFS archive can be imported with `python manage.py import_tgsrtc_gtfs --feed "C:\path\to\authorized-gtfs.zip" --accept-tgsrtc-terms`. APSRTC's JSON adapter uses `python manage.py import_apsrtc_feed --feed "C:\path\to\authorized-feed.json" --source-url "https://authorized-source.example/feed" --attribution "Required attribution" --confirm-authorized-use`. APSRTC services require staff verification in Django Admin before operator search can return them. Details and schema are in [RTC integration documentation](RTC_INTEGRATION.md).

Import commands read local files; they do not fetch feeds. No actual RTC feed or real-time GPS source is included or verified. TGSRTC static schedules are not live GPS. See the security and non-claims in the RTC guide before exposing imported services.

Windows PowerShell can run `powershell -ExecutionPolicy Bypass -File scripts/start-local.ps1` after reviewing the script.

Django reads the repository-root `.env` and `backend/.env` regardless of the current directory; environment variables already present in the process take precedence. A missing development secret is generated randomly in memory for that process only. Set a private key in `.env` for stable local sessions. Production mode requires `DJANGO_DEBUG=false` and a private key of at least 50 characters; it never uses the development fallback.

SQLite is used without database URL or TiDB settings. Set `DATABASE_URL` for PostgreSQL, or configure the TiDB variables documented in [DATABASE_SETUP.md](DATABASE_SETUP.md). These options are mutually exclusive. Do not copy production data into a demo environment.

The initial panel users are not public registrations. The backend defaults `PUBLIC_REGISTRATION_ENABLED` to false; if future customer self-registration is approved, enable it explicitly and set `VITE_PUBLIC_REGISTRATION_ENABLED=true` for the frontend. The registration API continues to assign only the customer role.

Troubleshooting:
- Registration/API returns 404 from Vite: ensure `frontend/.env` exists by copying `frontend/.env.example`, confirm `VITE_API_BASE_URL=/api/v1` and `VITE_DEV_PROXY_TARGET=http://127.0.0.1:8000`, and restart Vite. `.env.example` is not loaded automatically. Start Django separately with `python manage.py runserver 127.0.0.1:8000`.
- CORS errors: add the exact Vite origin to `CORS_ALLOWED_ORIGINS` and restart Django.
- `DisallowedHost`: add the exact browser hostname to `DJANGO_ALLOWED_HOSTS`.
- Frontend API errors: verify `VITE_API_BASE_URL` and `VITE_DEV_PROXY_TARGET`, then restart Vite after changing Vite variables.
- Migration errors: stop processes, run `python manage.py migrate --plan`, back up data, and only then run `python manage.py migrate`.
