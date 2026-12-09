# Internal demo API

All paths below are relative to `/api/v1/`. Internal endpoints require a JWT
for an active user with the `demo` role. Customer endpoints require a customer
JWT and return only the authenticated customer's demo bookings. Use
`Authorization: Bearer <access-token>`.

| Method | Path | Purpose |
|---|---|---|
| `GET` | `internal/demo/eligibility/` | Eligible counts, empty-state reasons, and designated-customer readiness |
| `GET` | `internal/demo/buses/?search=&page=` | Paginated search of explicitly eligible buses |
| `GET` | `internal/demo/buses/{bus_id}/journeys/` | Eligible journeys, ordered stops, and stored route geometry |
| `GET`, `POST` | `internal/demo/scenarios/` | List owned scenarios or create a scenario and isolated booking |
| `GET`, `PATCH`, `DELETE` | `internal/demo/scenarios/{id}/` | Read or update scenario notes/name, or delete an owned scenario |
| `POST` | `internal/demo/scenarios/{id}/control/` | Control simulated movement |
| `GET` | `customer/demo/bookings/` | Read the caller's demo bookings, positions, alerts, and responses |
| `POST` | `customer/demo/bookings/{id}/responses/` | Record a response for the caller's own demo booking |
| `POST` | `customer/demo/bookings/{id}/calls/{call_id}/` | Advance the caller's simulated call state |

## Create a scenario

```json
{
  "name": "Passenger protection rehearsal",
  "notes": "Optional demonstration notes",
  "bus": 12,
  "journey": 34,
  "boarding_stop": 56,
  "destination_stop": 78
}
```

`boarding_stop` and `destination_stop` are optional for existing API clients;
when omitted, the journey's route endpoints are used. The dashboard sends
explicitly selected stop IDs. The API rejects stops outside the selected
journey or a destination that does not follow the boarding point.

The response includes the scenario status, selected passenger stop names and
IDs, current/target stop, distance-based route progress, simulated coordinates,
designated customer identity, communication/response history, support request,
and chronological lifecycle events.

## Control movement

Post one of these actions as `{"action":"..."}`:

- `start`: validate the selection and initialize simulated GPS.
- `next_stop`, `previous_stop`: choose the next target stop.
- `advance`: advance one of ten distance-based interpolation steps for the
  selected stop segment; the dashboard calls this while a running scenario is
  moving.
- `pause`, `resume`: change persisted movement state.
- `end`: complete the scenario; repeated end requests are safe.
- `cancel`: cancel the scenario and any pending simulated calls/messages.

The dashboard's speed control adjusts the interval between `advance` requests;
it does not alter production journey timing. Ended, cancelled, and failed
sessions close passenger responses.

Invalid state transitions return a validation error. Position updates use the
selected journey's stored route geometry and are written only to demo tables.

## Passenger responses

Supported actions are `on_bus`, `coming`, `missed_bus`, `pause_alerts`,
`resume_alerts`, `cancel_reminders`, `arrived`, and `human_support`. Responses
are stored against the demo booking. `coming` does not promise that a bus will
wait; `missed_bus` does not cancel a ticket. Demo human-support requests do not
create production support tickets.

## Simulated calls, SMS, and support

The customer call endpoint accepts `{"action":"answer"}`, `{"action":
"play_message"}`, `{"action":"complete"}`, `{"action":"miss"}`, or
`{"action":"fail"}`. Actions
follow the persisted ringing → connected → message-playing → completed flow;
`miss` and `fail` transition to their respective terminal states. Invalid
transitions and calls belonging to another customer are rejected.
Voice language is copied from the customer's configured preference. Speech
synthesis, when available, runs only in the customer's browser.

SMS records and lifecycle events use explicit demo statuses such as
`delivered_simulated`; no message is sent. A `human_support` response creates a
single demo support request with `open` status for that demo booking and adds a
lifecycle event. Internal and customer responses expose its current status.
Lifecycle history also records scenario creation, bus/journey selection,
simulated GPS, stop progress, alert generation, call/SMS states, passenger
responses, and session end/cancellation/failure.

No API sends a real call or SMS, creates a production support ticket, or writes
to production GPS, alert, or booking records.
