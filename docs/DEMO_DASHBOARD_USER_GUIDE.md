# Internal demo dashboard user guide

## Before you start

An administrator must explicitly enable a verified active private bus and one
of its eligible future or running journeys. The journey must have a verified
route with ordered, coordinate-bearing stops and matching stored geometry. An
active customer account must be configured as the designated demo customer.
See [eligibility setup](./DEMO_ELIGIBILITY_SETUP.md).

Run the backend from `backend/` and the frontend from `frontend/`. Local
development can use SQLite:

```powershell
$env:DJANGO_USE_SQLITE = "true"
python manage.py migrate
python manage.py runserver 127.0.0.1:8000
```

In another terminal:

```powershell
cd ..\frontend
npm run dev
```

## Create and run a scenario

1. Sign in at `/internal/login` with the designated demo account. Passwords
   are provisioned locally and are not documented here.
2. At `/internal/demo-control`, search by bus number, registration number, or
   bus name. Only backend-eligible buses are returned.
3. Select the bus and one of its eligible journeys. Review the official route,
   ordered stops, geometry, and journey schedule.
4. Choose the passenger's boarding point and a later passenger destination.
   These can be intermediate stops; the bus's route endpoints remain unchanged.
5. Enter a scenario name and optional notes, then create the isolated demo
   booking.
6. Set **Simulation movement speed**, then press **Start simulation**. Use
   **Next stop** and **Previous stop** to choose a stop; simulated movement
   advances by route distance along the stored geometry. The map shows completed
   and remaining route, selected passenger stops, and current/next bus stops.
   Use **Pause**, **Resume**, **End simulation**, or **Cancel simulation** to
   control it.
7. Review the persisted lifecycle, position, stop, and communication histories.
   The customer sees a simulated incoming-call card and can answer or miss it.
   After answering, **Play voice message** uses local browser speech synthesis
   with the customer's configured language when supported. No telephone call
   is placed. SMS statuses are marked simulated and no message is sent.

## Customer experience

Sign in as the configured designated customer and open Customer Tracking.
The demo booking, route map, selected passenger stops, simulated position,
alert history, lifecycle events, support-request status, and available
responses appear there. Updates are polled from
the demo-only endpoint. Use response buttons to record a demo response;
responses do not modify production bookings. Human-support requests create a
demo-only request with visible status and do not create production support
tickets.

## End a demonstration

Choose **End simulation** to complete the session or **Cancel simulation** to
cancel it. Both stop movement and close customer responses; pending simulated
calls are cancelled. Simulated positions, communications, support requests,
and lifecycle events remain available in history. Neither action changes the
production journey or booking.

All map positions and communications are **SIMULATED**. No real bus, call,
SMS, payment, or external AI service is involved.
