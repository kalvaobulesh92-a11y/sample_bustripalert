# BusTripAlert — Deployment Guide

## 1. Frontend Deployment (Vercel)
- **Root Directory**: `frontend`
- **Framework Preset**: Vite
- **Build Command**: `npm run build`
- **Output Directory**: `dist`
- **SPA Routing**: Configured via `frontend/vercel.json` rewrite (`/(.*) -> /index.html`).
- **Environment Variables**:
  - `VITE_API_BASE_URL=https://<your-render-backend>.onrender.com/api`
  - `VITE_WS_BASE_URL=wss://<your-render-backend>.onrender.com/ws`

## 2. Backend Deployment (Render)
- Configured via `render.yaml` and `backend/Procfile` + `backend/build.sh`.
- **Root Directory**: `backend`
- **Build Command**: `./build.sh` (installs dependencies, collects WhiteNoise static files, runs migrations, runs `seed_geography`, and runs `validate_geography`).
- **Start Command**: `daphne -b 0.0.0.0 -p $PORT config.asgi:application`
- **Health Check Path**: `/api/health/`
- **Required Environment Variables**:
  - `DJANGO_SECRET_KEY` (or `SECRET_KEY` — generated strong random secret)
  - `DJANGO_DEBUG=False` (or `DEBUG=False`)
  - `DJANGO_ALLOWED_HOSTS=<your-render-domain>.onrender.com` (also auto-reads `RENDER_EXTERNAL_HOSTNAME`)
  - `DATABASE_URL=mysql://<user>:<password>@<host>:3306/<dbname>` (or `postgres://...` — both `PyMySQL` and `psycopg2-binary` are installed)
  - `FRONTEND_URL=https://<your-vercel-app>.vercel.app` (auto-appended to CORS & CSRF trusted origins)
  - `CORS_ALLOWED_ORIGINS=https://<your-vercel-app>.vercel.app`
  - `CSRF_TRUSTED_ORIGINS=https://<your-vercel-app>.vercel.app`
  - `REDIS_URL=redis://...` (optional; falls back to `InMemoryChannelLayer` + REST polling if omitted)

## 3. Local Development (SQLite)
Leave `DATABASE_URL` empty to use `backend/db.sqlite3`.

## 4. Geography and Route Master

The Render build runs migrations, seeds the current verified stop master and local route records, then validates the resulting data. The commands are safe to rerun:

```shell
python manage.py migrate --noinput
python manage.py seed_geography
python manage.py validate_geography
```

Run the same commands from the Render service Shell to update and verify the configured production database. Confirm the Render service is connected to its production `DATABASE_URL` before running them; local SQLite counts are not evidence of production records.

The checked-in master currently contains **5** active approved route records and **18** approved stop records. The routes' ordered coordinates are stop-location sequences, not verified road geometry or proof of a currently operated bus service; the API labels their geometry `UNVERIFIED`. The available stop coordinates cite OpenStreetMap (ODbL), but route-specific authoritative GTFS data is not checked in.

TGSRTC publishes static schedules, routes and stops in GTFS and requires attribution under its published terms: <https://www.tgsrtc.telangana.gov.in/open-data>. Download access is provided through a request form. No TGSRTC feed was supplied or imported for this verification. APSRTC route data was not available from its public portal during this check. Do not mark routes or geometry verified or claim a 30-route master until the relevant authorized GTFS feeds have been obtained, validated, imported idempotently and deployed.
