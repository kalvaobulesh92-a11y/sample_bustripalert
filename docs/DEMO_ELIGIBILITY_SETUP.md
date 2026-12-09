# Demo eligibility setup

Demo bus and journey eligibility are explicit opt-ins. Existing records must
be reviewed by an administrator; the application does not enable them
automatically.

## Prepare the designated customer

Create or verify an active customer account using the existing account
provisioning workflow. Configure `BUS_TRIP_DEMO_CUSTOMER_USERNAME` in the
backend environment to that exact username. Do not put its password in source
control or documentation.

## Enable a private bus

In Django Admin, open **Fleet → Buses** and verify:

- The registration number and operator are correct.
- The bus is active and verified.
- Its operator is active and has the operator role.
- **Demo eligible** is explicitly selected.

Bus eligibility can be reviewed using the list filters and registration,
name, fleet, and operator search. The current Bus model has no bus-type field;
the application does not invent one.

## Enable a journey

In **Journeys → Journeys**, select a journey belonging to that same bus and
verify:

- The journey is private (not linked to an RTC service).
- It is scheduled in the future or currently running.
- Its route is verified and has the correct ordered source, intermediate, and
  destination stops.
- Every stop is verified and has coordinates.
- Stored route geometry is usable and follows the ordered stops.
- **Demo eligible** is explicitly selected.

The API revalidates these conditions when listing buses and creating a
scenario. A route without valid geometry is not made eligible.

## Diagnose an empty bus list

Sign in as the demo user and inspect:

```text
GET /api/v1/internal/demo/eligibility/
```

The response includes counts, reasons, and designated-customer readiness.
Common blockers include an inactive or unverified bus, a bus not explicitly
enabled, no linked private journey, a past scheduled journey, a journey not
enabled, invalid route ownership, or missing/inconsistent stop geometry.

Do not bypass the eligibility filter to make a bus appear. Do not use RTC
records, fabricated coordinates, or a production customer's existing booking
as demo data.
