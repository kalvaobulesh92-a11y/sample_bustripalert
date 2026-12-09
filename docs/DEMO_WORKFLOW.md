# Internal bus demo workflow

## Status and data boundary

The internal demo is a controlled simulation, not live tracking. It references existing `Bus`, `Journey`, `Route`, and verified stop rows read-only. Scenario state, demo bookings, simulated GPS updates, simulated alerts, and passenger responses are stored in separate `internal_demo` tables. The demo control and customer response APIs never write to production `Booking`, `Journey.status`, `GPSUpdate`, or `AlertEvent` rows, and they never send voice/SMS notifications.

The designated customer account sees its own demo booking on Customer Dashboard, Active Journey, and Customer Tracking. The default account is `bus_customer`; set `BUS_TRIP_DEMO_CUSTOMER_USERNAME` to an active customer username to change it. This is a demo booking only, not a production booking, payment, or ticket.

## Enable an existing bus and journey

Both opt-ins default to false and are editable only by staff with the corresponding Django model permissions:

1. In **Fleet → Buses**, review the bus's active and verified status, confirm its owner is an active operator, and explicitly set **Demo eligible**.
2. In **Journeys → Journeys**, filter by bus, status, route verification, and demo eligibility. Select a future scheduled or running private-bus journey for that same bus and explicitly set **Demo eligible**.
3. Keep the route verified. Its route geometry must be usable and ordered consistently with every verified route stop; endpoints and all intermediate stops need coordinates.
4. Do not select RTC-linked journeys. They are intentionally excluded.

The API rechecks bus ownership, operator role, journey-to-bus association, schedule status, demo flags, and route/stop/geometry data when listing and creating a session. The bus list includes only buses that have at least one eligible journey. Use `GET /api/v1/internal/demo/eligibility/` for the diagnostic counts and exact reasons an empty list is returned. The internal dashboard has a retry control that calls both status and list APIs; it does not merely reload the page. Existing records are never automatically enabled, and no sample buses or journeys are generated.

The `Bus` model does not currently have a bus-type field; the API returns `bus_type: null` rather than inferring or inventing one. The designated customer must also exist as an active customer account. Set `BUS_TRIP_DEMO_CUSTOMER_USERNAME` to the intended account; the server will not select an arbitrary production customer.

## Operator workflow

Open `/internal/demo-control` as the authenticated Internal Demo user:

1. Search the paginated eligible bus list by bus number, registration number, or bus name, or leave search blank to browse.
2. Choose a bus, then one of its eligible journeys. The page shows the retrieved route, ordered stops, and published route geometry.
3. Choose the passenger's boarding stop and a later passenger destination from that journey's ordered stops. The bus route endpoints remain the official stored endpoints.
4. Create a demo session. The backend links a separate `DemoBooking` to the configured demo customer and validates that both selected passenger stops belong to the route and are correctly ordered.
5. Set the simulation speed, then start, select the next/previous stop, pause/resume, end, or cancel the session. Each stop segment advances in ten distance-based steps along the stored route geometry. The map shows completed and remaining route, passenger boarding/destination markers, and current/next stops.
6. The shared protection rules process these demo updates against `DemoBooking` only. A persistent lifecycle stream records session, GPS, stop, alert, communication, response, support, and control events. Demo destination thresholds are evaluated from the simulated position even between route stops.

The bus/journey reference cannot be changed after creation. Deleting a session cascades only its demo-specific records.

## Customer view and responses

The authenticated designated customer sees the selected passenger stops, simulated marker, route progress, latest timestamp, simulated calls/SMS, support status, lifecycle, and response history under Customer Tracking. The marker tooltip and surrounding UI explicitly say **SIMULATED**; it must not be interpreted as live GPS. The customer can answer or miss a simulated call and play the voice message locally in the configured language when browser speech synthesis supports it. The customer may also record `on_bus`, `coming`, `missed_bus`, `pause_alerts`, `resume_alerts`, `cancel_reminders`, `arrived`, or `human_support`. The API authorizes the customer against `DemoBooking.customer` and stores the response on `DemoPassengerResponse`; a support request is demo-only and never creates a production ticket.

Customer demo activity is read through `GET /api/v1/customer/demo/bookings/` and responses are submitted to `POST /api/v1/customer/demo/bookings/{id}/responses/`. These endpoints require a customer JWT and return only that customer's demo bookings. Demo tokens cannot access these customer endpoints or production APIs.

## API contract

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/v1/internal/demo/eligibility/` | Counts and reasons for missing eligible buses/journeys and designated-customer readiness |
| GET | `/api/v1/internal/demo/buses/?search=&page=` | Paginated, explicitly enabled bus search |
| GET | `/api/v1/internal/demo/buses/{bus_id}/journeys/` | Eligible journeys, ordered stops, and route geometry |
| GET/POST | `/api/v1/internal/demo/scenarios/` | List owned sessions / create a demo booking |
| GET/PATCH/DELETE | `/api/v1/internal/demo/scenarios/{id}/` | Read/update name and notes/delete owned session |
| POST | `/api/v1/internal/demo/scenarios/{id}/control/` | Session controls: `start`, `next_stop`, `previous_stop`, `pause`, `resume`, `advance`, `end`, `cancel` |
| GET | `/api/v1/customer/demo/bookings/` | Customer-scoped demo booking, position, and alert history |
| POST | `/api/v1/customer/demo/bookings/{id}/responses/` | Customer-scoped demo passenger response |
| POST | `/api/v1/customer/demo/bookings/{id}/calls/{call_id}/` | Customer-scoped simulated call state transition |

`POST /internal/demo/scenarios/` accepts `name`, `notes`, `bus`, and `journey` IDs, plus optional `boarding_stop` and `destination_stop` IDs. When omitted, the route endpoints are used. The source/destination labels are populated from the selected verified route; callers cannot supply them. The backend validates the selected passenger stops and creates one demo booking for the designated active customer in the same transaction.

## Current database and limitations

The local SQLite database was checked on 2026-12-09. It contains four users, one bus, one journey, zero demo scenarios, zero demo bookings, and zero demo GPS updates. The bus is active, verified, demo-enabled, and owned by an active operator. Its only private journey is scheduled in the past and is not demo-enabled; it must not be made eligible for a new simulation. Create or select a future private journey through the normal workflow and explicitly review it in Django Admin. The eligibility endpoint reports both blockers and returns zero eligible buses. The configured default designated customer is not present as an active customer, so set `BUS_TRIP_DEMO_CUSTOMER_USERNAME` to an intended active customer before scenario creation. No records were reset, enabled, or deleted for this inspection.

Simulated positions are derived by interpolation over the selected route's stored geometry. The simulation requires geometry that matches the verified stop order; routes without usable geometry are not selectable. No live GPS provider, vehicle matching, ETA, fare, RTC schedule change, external notification, or official ticket is involved.
