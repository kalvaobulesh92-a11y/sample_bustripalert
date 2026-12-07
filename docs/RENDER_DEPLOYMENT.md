# Render deployment

1. Provision a persistent PostgreSQL database and a Render web service from this repository.
2. Use `backend` as the service root directory; Render configuration is in `render.yaml`. Set `DJANGO_ALLOWED_HOSTS` to the exact Render hostname if the automatic `RENDER_EXTERNAL_HOSTNAME` is not available.
3. Configure `DJANGO_SECRET_KEY`, `DATABASE_URL`, `DJANGO_ALLOWED_HOSTS`, `CORS_ALLOWED_ORIGINS`, and `CSRF_TRUSTED_ORIGINS` in the Render dashboard.
4. Set `DJANGO_DEBUG=false`. The build command collects static files and runs migrations.
5. Configure the health check to `/health/`; verify the service, admin, token endpoint, CORS, and database before accepting traffic.
6. Configure the Vercel origin in CORS/CSRF settings. Run a backup and restore drill before storing real passenger data.

Do not store important records in ephemeral local files. Deployment has not been performed or verified here.
