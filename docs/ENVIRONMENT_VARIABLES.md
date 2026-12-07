# Environment variables

## Backend root `.env`

| Variable | Required | Purpose |
|---|---|---|
| `DJANGO_SECRET_KEY` | Yes in production | Django signing/encryption secret |
| `DJANGO_DEBUG` | Yes | `true` only for local development |
| `DJANGO_ALLOWED_HOSTS` | Yes in production | Comma-separated exact hostnames |
| `DATABASE_URL` | Production yes; local optional | PostgreSQL URL; omit for SQLite |
| `TIDB_HOST` | TiDB only | TiDB Cloud gateway hostname; mutually exclusive with `DATABASE_URL` |
| `TIDB_PORT` | TiDB only | MySQL-compatible gateway port, normally `4000` |
| `TIDB_USER` | TiDB only | TiDB database username |
| `TIDB_PASSWORD` | TiDB only | TiDB database password; keep only in an ignored local/deployment secret store |
| `TIDB_DATABASE` | TiDB only | Database/schema name |
| `CA_PATH` | TiDB only | Absolute path to an existing TiDB CA certificate; TLS CA verification is required |
| `SQLITE_DB_NAME` | No | Optional absolute or relative SQLite file path; defaults to `backend/db.sqlite3` |
| `CORS_ALLOWED_ORIGINS` | Yes | Exact frontend origins, comma-separated |
| `CSRF_TRUSTED_ORIGINS` | Yes when CSRF is used | Exact HTTPS frontend origins |
| `RENDER_EXTERNAL_HOSTNAME` | Optional | Render normally supplies this automatically |
| `BUS_TRIP_DEMO_CUSTOMER_USERNAME` | Optional | Active customer username receiving isolated demo bookings; defaults to `bus_customer` |

Set either `DATABASE_URL` or all required `TIDB_*` values and `CA_PATH`, not both. TiDB settings fail startup when required values or the CA file are missing. No credentials or secrets belong in source control. `.env.example` contains blank placeholders only.

## Frontend `frontend/.env`

| Variable | Required | Purpose |
|---|---|---|
| `VITE_API_BASE_URL` | Yes | API base, typically `/api/v1` locally or `https://backend.example/api/v1` in production |
| `VITE_DEV_PROXY_TARGET` | Local only | Django origin used by Vite proxy |

Vite variables prefixed `VITE_` are visible to browser JavaScript. Never place Django secrets or database credentials in them.
