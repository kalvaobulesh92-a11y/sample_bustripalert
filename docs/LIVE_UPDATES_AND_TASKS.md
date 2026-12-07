# Live updates and background work

The application does not create real phone calls or SMS. Alert events are simulated and stored in the database.

## Live updates

The customer notification page polls `/api/v1/alerts/` every 30 seconds. This is the supported fallback for Render and hosting providers that do not provide persistent WebSocket infrastructure. A WebSocket deployment requires a separate ASGI process, a shared channel layer such as Redis, routed WebSocket authentication, and proxy support; none of those external services are assumed by this repository.

## Scheduled reminders

The current alert engine is event-driven: fresh operator GPS updates invoke the unified protection service. This is correct for devices or integrations that push GPS to the API. It does not assume that the Render web process will remain available continuously.

For scheduled reminders independent of GPS events, configure a Render Cron Job or another external scheduler to invoke a Django management command against the deployed database. A scheduler must use the same database, remain authenticated for only internal operations, be idempotent, and use the booking/alert unique constraints. The repository does not claim to have a running external scheduler because no Render account or credentials were provided.

No Celery, Redis, or paid background worker is mandatory for the polling-only initial version.
