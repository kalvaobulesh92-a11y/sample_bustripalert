# Deployment configuration

Render's service and managed database configuration is in the repository-level `render.yaml`. Vercel must use `frontend/` as the project root and `frontend/vercel.json` provides SPA fallback routing. Configure environment variables in the providers' dashboards; do not commit a populated `.env`.
