# Deployment configuration

Render's service and managed database configuration is in the repository-level `render.yaml`. Vercel must use `frontend/` as the project root and `frontend/vercel.json` provides SPA fallback routing. Configure environment variables in the providers' dashboards; do not commit a populated `.env`.

## Render environment

Configure these variables on the Django service:

- `DJANGO_ENV=production`
- `DJANGO_DEBUG=false`
- `DJANGO_USE_SQLITE=false`
- `DJANGO_SECRET_KEY=<a private value of at least 50 characters>`
- `DATABASE_URL=<the Render PostgreSQL database connection string>`
- `DJANGO_ALLOWED_HOSTS=sample-bustripalert-1.onrender.com`
- `CORS_ALLOWED_ORIGINS=https://sample-bustripalert.vercel.app`
- `CSRF_TRUSTED_ORIGINS=https://sample-bustripalert.vercel.app`
- `BUS_TRIP_DEMO_CUSTOMER_USERNAME=<existing active customer username>`
- `PUBLIC_REGISTRATION_ENABLED=true`

`render.yaml` declares the non-secret hostname and origin values. Render also supplies `RENDER_EXTERNAL_HOSTNAME` automatically. Use Render's generated database URL or managed database binding. Do not configure SQLite in production.

## Vercel environment

Set this variable for Production, Preview and Development deployments as appropriate:

`VITE_API_BASE_URL=https://sample-bustripalert-1.onrender.com`

The same value is in `frontend/.env.production`. Vite reads environment variables at build time, so changing the Vercel value requires a new deployment.
Also set `VITE_PUBLIC_REGISTRATION_ENABLED=true` in Vercel so customer registration links and the `/register` route are included in the frontend build.

## Local frontend and backend

The checked-in `frontend/.env.development` points at `http://127.0.0.1:8000`; Vite serves on `http://localhost:5173`. Django enables those two localhost origins only while `DEBUG=true`.

From the repository root, start the backend in one PowerShell terminal:

```powershell
cd backend
$env:DJANGO_USE_SQLITE="true"
python manage.py migrate
python manage.py runserver 127.0.0.1:8000
```

In another terminal:

```powershell
cd frontend
npm install
npm run dev
```

For production, Render redeployment is needed after backend settings, `render.yaml`, or Render environment changes. Vercel redeployment is needed after `VITE_API_BASE_URL` changes.
