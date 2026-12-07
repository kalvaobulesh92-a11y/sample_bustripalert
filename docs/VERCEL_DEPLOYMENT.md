# Vercel deployment

1. Import the repository in Vercel and set the project root to `frontend`.
2. Build command: `npm run build`; output directory: `dist`; install command: `npm install`.
3. Set `VITE_API_BASE_URL` to the exact HTTPS Django API base ending in `/api/v1`.
4. Do not set `VITE_DEV_PROXY_TARGET` in Vercel production.
4. Configure Django `CORS_ALLOWED_ORIGINS` to the exact Vercel site origin and `CSRF_TRUSTED_ORIGINS` to its HTTPS origin.
5. Deploy and verify direct refresh of `/`, `/search`, `/login`, and other client routes. `frontend/vercel.json` contains the SPA rewrite.

No deployment was performed from this workspace; supply your own Vercel account and API URL.
