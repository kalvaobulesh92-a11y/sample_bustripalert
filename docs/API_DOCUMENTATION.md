# API documentation (initial endpoints)

Base path: `/api/v1/`. JSON errors are returned with HTTP status codes. JWT authentication uses `Authorization: Bearer <access-token>`.

The service health endpoint is `GET /health/`; it checks connectivity to the configured database.

| Method | Path | Access | Purpose |
|---|---|---|---|
| POST | `/auth/register/` | Disabled by default; configurable, rate-limited | Create a customer account only; public input cannot choose a role |
| POST | `/auth/token/` | Public, rate-limited | Obtain JWT access and refresh tokens |
| POST | `/auth/token/refresh/` | Public | Refresh an access token |
| POST | `/auth/logout/` | Authenticated | Blacklist this user's refresh token |
| GET/PATCH | `/auth/me/` | Authenticated | Read/update profile preferences |
| GET | `/stops/?search=` | Public | Verified stops |
| GET | `/routes/?search=` | Public | Verified routes whose endpoints and intermediate stops are verified |
| GET | `/journeys/` | Public | Paginated verified journeys; accepts source, destination, date, query, status_group |
| GET/POST | `/operator/buses/` | Operator | List own private buses / submit a bus for admin verification |
| GET/PATCH/PUT/DELETE | `/operator/buses/{id}/` | Owning operator | Read or manage an owned bus; buses with journeys cannot be deleted |
| GET/POST | `/operator/journeys/` | Operator | List/create journeys using own verified buses and verified routes |
| GET/PATCH/PUT/DELETE | `/operator/journeys/{id}/` | Owning operator | Read/update an owned future journey; delete only if no bookings or GPS history exist |
| GET | `/operator/rtc-feed-status/?provider=&source_type=` | Operator | Check feed import status, source type, counts, last successful update and failure reason |
| GET | `/operator/rtc-services/?provider=&source_type=&search=&page=` | Operator | Paginated search of active, verified services in one selected provider/source dataset |
| POST | `/operator/rtc-journeys/` | Operator | Create a separate BusTripAlert journey linked to a verified RTC service |
| GET | `/operator/bookings/` | Operator | List bookings for the caller's own journeys, without passenger contact details |
| POST | `/operator/tickets/validate/` | Operator | Validate a signed QR payload only when its booking belongs to the caller's fleet |
| GET/POST | `/bookings/` | Customer | List own bookings / reserve a configured seat |
| GET | `/bookings/{id}/` | Booking owner | Read one owned booking and signed QR payload when confirmed and simulated-paid; other customers receive 404 |
| POST | `/bookings/{id}/cancel/` | Booking owner | Cancel before departure |
| POST | `/bookings/{id}/simulate-payment/` | Booking owner | Clearly labelled local payment simulation; never charges money |
| POST | `/tracking/updates/` | Operator | Record an idempotent GPS event for own journey |
| GET | `/alerts/` | Customer | Read only alert history attached to the caller's bookings |
| GET/POST | `/bookings/{id}/responses/` | Booking owner | Read or submit passenger responses, including pause/resume reminders; cancelling reminders is permanent and cannot be resumed |
| GET/POST | `/support/tickets/` | Customer | Read own support/complaint history or create a ticket; optional booking must belong to the caller |
| GET | `/admin/dashboard/` | Platform admin role | Read aggregate operational counts; does not expose customer contact details or modify records |
| GET | `/internal/demo/eligibility/` | Internal demo role | Return eligible record counts, empty-state reasons, and designated-customer readiness |
| GET | `/internal/demo/buses/?search=&page=` | Internal demo role | Search paginated buses explicitly enabled for demos and having an eligible private journey |
| GET | `/internal/demo/buses/{bus_id}/journeys/` | Internal demo role | List eligible verified private journeys, route geometry, and ordered verified stops for the selected bus |
| GET/POST | `/internal/demo/scenarios/` | Internal demo role | List own sessions or create an isolated demo booking referencing the selected bus and journey |
| GET/PATCH/DELETE | `/internal/demo/scenarios/{id}/` | Owning internal demo account | Read, edit scenario name/notes, or delete an owned session; bus and journey references cannot be changed |
| POST | `/internal/demo/scenarios/{id}/control/` | Owning internal demo account | `start`, `next_stop`, `previous_stop`, `pause`, `resume`, `advance`, or `end` simulated movement |
| GET | `/customer/demo/bookings/` | Designated customer account | Read own isolated demo bookings, simulated position, route and demo alerts |
| POST | `/customer/demo/bookings/{id}/responses/` | Owning designated customer | Record a passenger response against the demo booking only |

Booking creation accepts `journey`, `seat_number`, and optionally both `boarding_stop` and `destination_stop`. It creates a `pending_payment` booking with a 10-minute seat hold. The payment simulator may confirm it without collecting money. Operator-entered buses must be verified by an administrator before they become passenger-bookable.

RTC service search is backed by imported local snapshots, not a remote provider API. `provider` must be `APSRTC` or `TGSRTC`; `source_type` isolates `OFFICIAL`, `AUTHORIZED`, and (APSRTC only) `COMMUNITY` records. Search is optional, paginated, and matches service identifiers/names, route, source and destination. Missing feeds and failed imports are reported by the status endpoint; a valid feed with no matching search results returns an empty page. Community APSRTC results carry the disclaimer “Unofficial community data – not verified or endorsed by APSRTC.” The RTC journey create body is:

```json
{
  "service": 123,
  "journey_date": "2030-01-15",
  "departure_time": "08:05:00",
  "arrival_date": "2030-01-15",
  "arrival_time": "12:00:00",
  "seat_capacity": 2,
  "seat_numbers": ["BTA-1", "BTA-2"]
}
```

The date and times are BusTripAlert journey details entered or confirmed by the operator. They do not update the RTC's published schedule. Seats are BusTripAlert inventory only. Imported service provenance and stop times are returned for review; static timetable data is not live GPS. RTC journeys reject private-bus schedule edits and manual GPS updates. See [RTC integration documentation](RTC_INTEGRATION.md) for feed import, review, terms and provider limitations.

Public customer registration is enabled in local development and the configured Vercel/Render deployment. It creates customer accounts only; the `create_panel_users` management command provisions operator/admin/demo accounts separately. The registration serializer does not accept a role or staff permissions. Demo JWTs are rejected by production APIs outside the authentication and reserved internal-demo namespaces. Staff access to Django Admin is governed by Django's staff and model permissions; the React admin endpoint is read-only.

Internal demo sessions use production `Bus`, `Journey`, and verified `Route` records as read-only references; staff with model permissions must explicitly mark both the bus and the private journey `demo_eligible` (default false). The list requires an active verified private bus owned by an active operator, plus a future scheduled or running journey for that bus with matching ownership, verified stops, and usable matching geometry. A demo session creates a separate `DemoBooking` for the configured designated active customer, plus sandbox-only GPS updates, alert events, and response records. Simulated positions move along route geometry and are never written to production GPS or sent to external SMS/voice services. Demo JWTs cannot use production APIs, and customer demo endpoints are scoped to the designated customer. Set `BUS_TRIP_DEMO_CUSTOMER_USERNAME` to the intended existing customer username; no arbitrary customer fallback is used. RTC-linked journeys and routes without verified stop coordinates and usable matching geometry are not selectable. RTC feed adapters and RTC-linked journey creation are implemented, but actual provider data/API connectivity and live GPS are not verified. Payment and calls/SMS remain simulated only.
