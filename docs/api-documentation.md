# BusTripAlert — API Documentation

Base URL (local): `http://localhost:8000/api`
Interactive OpenAPI / Swagger UI: `/api/docs/`
Health Check: `GET /api/health/`

## 1. Authentication (`/api/auth/`)
| Method | Endpoint | Auth | Description |
| --- | --- | --- | --- |
| POST | `/api/auth/register/` | Public | Registers a `CUSTOMER` account only (ignores any role parameter). |
| POST | `/api/auth/login/` | Public | Returns `{access, refresh, user}`. |
| POST | `/api/auth/refresh/` | Public | Rotates JWT refresh token. |
| POST | `/api/auth/logout/` | JWT | Blacklists refresh token. |
| GET/PATCH | `/api/auth/profile/` | JWT | Retrieve or update own profile & voice language (`en`, `te`, `hi`, `ur`). |

Example `POST /api/auth/register/` request:
```json
{
  "full_name": "Ananya Rao",
  "phone_number": "+919876543210",
  "email": "ananya@example.com",
  "password": "StrongPassword@123",
  "confirm_password": "StrongPassword@123",
  "preferred_voice_language": "te"
}
```

## 2. Geography (`/api/geography/`)
| Method | Endpoint | Auth | Description |
| --- | --- | --- | --- |
| GET | `/api/geography/locations/` | Public | Verified states, districts, cities, and approved bus stops. |
| GET | `/api/geography/states/`, `/districts/`, `/cities/`, `/mandals/`, `/localities/`, `/villages/` | Public | Paginated verified hierarchy lists (filterable by parent ID). |
| GET | `/api/geography/stops/` | Public | Searchable approved active stops (`?q=`, `?city=`, `?state=`, spacing-tolerant + alias matching). |
| GET | `/api/geography/pickup-points/`, `/search/` | Public | Approved pickup points & paginated spacing-tolerant location search. |
| GET | `/api/geography/sources/` | Public | Dataset provenance (`LocationDataSource`). |
| GET | `/api/geography/routes/?q=<query>` | Public | Active approved routes; optional partial, case-insensitive search by route code/name, origin, destination, city, or state. |
| GET | `/api/geography/routes/{id}/` | Public | Active approved route details, endpoints, provenance, geometry verification status, and ordered stops. |
| GET | `/api/geography/routes/{id}/stops/` | Public | Ordered active, approved stops with stable stop IDs, state, GPS coordinates, and stop-data source. |
| POST | `/api/geography/stops/custom-request/` | OPERATOR | Submit custom pickup point for admin approval. |
| PATCH | `/api/geography/stops/{id}/request-coordinate-change/` | OPERATOR | Request coordinate change (deactivates stop until re-approved). |

## 3. Journeys & Search (`/api/journeys/`)
| Method | Endpoint | Auth | Description |
| --- | --- | --- | --- |
| GET | `/api/journeys/locations/` | Public | Verified sources; with `?source_stop_id=`, returns valid downstream destinations only. |
| GET | `/api/journeys/search/` | Public | Search by `source_stop_id`, `destination_stop_id`, `date`, `q`, `status`, `provider`. |
| GET | `/api/journeys/{id}/` | Public | Verified journey details, ordered stops, tracking freshness. |
| GET | `/api/journeys/{id}/seats/` | Public | Segment-aware seat map (`2+2`/`2+1`) for private bookable journeys. |

## 4. Bookings & Seats (`/api/seats/`, `/api/bookings/`)
| Method | Endpoint | Auth | Description |
| --- | --- | --- | --- |
| POST | `/api/seats/hold/` | JWT | Temporarily hold selected seats (`409` on overlap/conflict). |
| GET/POST | `/api/bookings/` | JWT | List own bookings or confirm booking with simulated payment. |
| GET | `/api/bookings/{id}/` | JWT | Retrieve own booking. |
| POST | `/api/bookings/{id}/cancel/` | JWT | Cancel own booking & record simulated refund. |
| GET | `/api/bookings/payments/` | JWT | Simulated payment history. |

## 5. Operator Fleet & Journeys (`/api/operator/`)
Protected by `OPERATOR` role and object-level ownership:
- `GET/PATCH /api/operator/profile/`
- `GET /api/operator/bus-types/`
- `GET/POST /api/operator/buses/`, `GET/PATCH/DELETE /api/operator/buses/{id}/`, `POST /api/operator/buses/{id}/toggle-active/`
- `GET/POST /api/operator/journeys/`, `GET/PATCH /api/operator/journeys/{id}/`
- `GET /api/operator/bookings/`

## 6. Tracking & Protection (`/api/tracking/`, `/api/protection/`)
- `GET /api/tracking/{journey_id}/` — Live/Stale/Unavailable status + route progress.
- `POST /api/tracking/{journey_id}/ingest/` — Operator/Admin GPS ingestion (`latitude`, `longitude`, `speed_kmh`).
- `GET /api/protection/sessions/`, `GET /api/protection/boarding/`, `GET /api/protection/destination/`
- `GET/POST /api/protection/responses/` — Passenger actions (`I_AM_IN_THE_BUS`, `I_AM_COMING`, `I_MISSED_THE_BUS`, `CANCEL_REMINDERS`, `PAUSE_ALERTS`, `RESUME_ALERTS`, `HUMAN_SUPPORT`, `CONFIRM_DESTINATION_ALIGHT`) or natural-language text fallback.

## 7. Notifications, Messages, Support & RTC
- `GET /api/notifications/`, `POST /api/notifications/read-all/`
- `GET /api/messages/`, `POST /api/messages/calls/{id}/action/`
- `GET/POST /api/support/`, `GET /api/support/{id}/`, `POST /api/support/{id}/messages/`
- `GET /api/rtc/status/`, `GET /api/rtc/references/`

## 8. Admin (`/api/admin/`) & Internal Demo (`/api/internal/demo/`)
- `/api/admin/*` strictly requires `ADMIN` role (`overview`, `customers`, `operators`, `buses`, `geography`, `journeys`, `bookings`, `payments`, `support`, `reports`, `audit-logs`).
- `/api/internal/demo/*` strictly requires `DEMO` role (`setup-options`, `sessions`, `sessions/{id}/control/`).
