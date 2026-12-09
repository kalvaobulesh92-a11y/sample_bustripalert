# Internal demo dashboard implementation

## Architecture

The internal dashboard is part of the existing React application at
`/internal/demo-control`. Its APIs are mounted under `/api/v1/internal/demo/`
and require an authenticated user with the `demo` role. Customer tracking uses
the separate `/api/v1/customer/demo/` API and scopes records to the signed-in
customer.

The dashboard references existing buses, journeys, routes, and verified stops.
Bus and journey demo eligibility are explicit, staff-managed flags. A scenario
creates a separate `DemoBooking`; simulated GPS, communication events, and
passenger responses are stored in the `internal_demo` app. They do not update
production bookings, GPS, or alert rows and do not send external calls or SMS.

## Current workflow

1. The demo user searches the backend's paginated eligible-bus list.
2. The dashboard loads eligible journeys for the selected bus, including the
   stored geometry and ordered stops.
3. The user selects a passenger boarding point and a later destination stop.
   The API verifies both stops belong to the selected journey and are correctly
   ordered.
4. Scenario creation links the designated active demo customer and creates an
   isolated demo booking.
5. Start, next/previous stop, pause/resume, end, and cancel controls update
   persisted scenario state. Movement follows the stored geometry using
   distance-based interpolation in ten steps per selected stop segment. The
   operator can adjust the simulation tick speed.
6. The map highlights passenger boarding/destination stops, current/next stops,
   the simulated vehicle, and completed versus remaining route.
7. The shared protection processor creates idempotent demo-only voice/SMS
   events. A separate lifecycle log records session, GPS, stop, alert,
   communication, response, support, and control events. Customer call controls
   simulate ringing, answer, local voice playback, completion, missed, and
   failed calls;
   the playback uses the customer's configured voice language when supported.
   SMS rows are explicitly marked delivered only in the demo.
8. A human-support response creates one demo-scoped support request and lifecycle
   event. Its status is visible to the customer and demo operator; it never
   creates a production support ticket.

## Security and integrity

- Internal APIs check authentication and the demo role on the backend.
- Scenario reads and controls are owner-scoped.
- Customer demo records and responses are customer-scoped.
- Production route and bus records are read-only references in the demo flow.
- Buses/journeys are not made eligible automatically.
- Route geometry and verified ordered stops are required before simulation.
- All positions and communications are explicitly presented as simulated.

## Known limitations

- The local database may have no eligible future private journey or designated
  customer. The eligibility endpoint explains the current blockers; do not
  enable or fabricate records just to populate the dashboard.
- The Bus model has no bus-type field, so the API does not infer a private/RTC
  bus type. RTC-linked journeys are excluded.
- No real GPS, telephone, SMS, AI, payment, or background scheduler is
  connected. Call and message statuses describe demo state only.
- Browser speech synthesis is local and user-triggered. Browser language and
  voice availability vary; a call can be completed manually if playback is
  unavailable.
- The lifecycle stream captures successful demo transitions and rejected
  control actions; it is demo functionality, not a production audit log.
- The full admin-to-demo-customer browser workflow has not been run as an
  end-to-end Playwright test.

For data setup, see [demo eligibility setup](./DEMO_ELIGIBILITY_SETUP.md).
For dashboard steps, see the [user guide](./DEMO_DASHBOARD_USER_GUIDE.md).
For API requests, see [demo API documentation](./DEMO_API_DOCUMENTATION.md).
