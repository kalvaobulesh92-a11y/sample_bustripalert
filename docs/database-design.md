# BusTripAlert — Database Design

## Overview
- **Local Development**: SQLite (`backend/db.sqlite3`)
- **Production**: MySQL-compatible (`DATABASE_URL=mysql://...` via `dj-database-url` + `PyMySQL`)

## Entity Summary & Relationships

### 1. `accounts`
- `User`: Custom `AbstractBaseUser` (`email`, `phone_number`, `full_name`, `role` in `CUSTOMER`/`OPERATOR`/`ADMIN`/`DEMO`, `preferred_voice_language` in `en`/`te`/`hi`/`ur`).
- `CustomerProfile` (1:1 `User`), `AdminProfile` (1:1 `User`), `UserPreferences` (1:1 `User`).
- `AuditLog`: Immutable record of administrative/security events (`actor`, `action`, `target_type`, `target_id`, `details`, `ip_address`).

### 2. `geography`
- Hierarchy: `State` → `District` → `City` / `Mandal` → `Locality` / `Village`.
- `BusStop`: Verified stops with `latitude`, `longitude`, `source_type`, `approval_status`, `submitted_by`, `approved_by`.
- `LocationApproval`: Custom pickup point request & coordinate-change re-approval workflow (`PENDING`, `APPROVED`, `REJECTED`).
- `Route` & `RouteStop`: Directional routes with ordered stops (`uniq_route_stop_order`, `uniq_route_bus_stop`) and `geometry` (`[[lat, lng], ...]`).

### 3. `fleet`
- `Operator`: Linked 1:1 to `User` (`owner`) for private operators, or `APSRTC_REF`/`TGSRTC_REF` for reference records.
- `BusType`, `Bus` (with normalized search identifier, `2+2` or `2+1` layout, verification status), and `Seat` (`uniq_seat_per_bus`).

### 4. `journeys`
- `Journey`: Links `Operator`, `Bus`, `Route`, `journey_date`, `departure_datetime`, `arrival_datetime`, `status`, `eligibility_status`, `is_bookable`, `source_provider`.
- `JourneyStop`: Ordered stop schedule on a journey (`uniq_journey_stop_order`, `uniq_journey_bus_stop`).
- `JourneyProviderReference`: External RTC/GTFS metadata (explicitly excludes RTC seat availability, layouts, and fares).

### 5. `bookings`
- `SeatHold`: Time-limited hold per seat/segment (`hold_token`, `expires_at`, `is_active`).
- `Booking`: Passenger booking (`booking_reference`, `boarding_stop`, `destination_stop`, `status`, `total_amount`, `is_demo`).
- `BookingSeat`: Seat assignment validated against overlapping journey segments inside `transaction.atomic()` with row locking.
- `PaymentSimulation`: Simulated payment ledger (`is_simulated=True`).
- `BookingStatusHistory`: Transition audit trail.

### 6. `tracking`
- `VehicleTrackingSession` (1:1 `Journey`): Authoritative tracking state (`LIVE`, `STALE`, `UNAVAILABLE`, `PAUSED`, `COMPLETED`).
- `GPSLocation`: Telemetry history with `is_demo` separation.

### 7. `protection`
- `ProtectionSession` (1:1 `Booking`): Independent per-passenger boarding & destination protection state.
- `AlertDispatchLog`: Idempotency guard (`uniq_protection_stage_alert` on `(protection_session, alert_category, stage_code)`).
- `PassengerResponse`: Passenger actions (`I_AM_IN_THE_BUS`, `I_AM_COMING`, `I_MISSED_THE_BUS`, `CANCEL_REMINDERS`, `PAUSE_ALERTS`, `RESUME_ALERTS`, `HUMAN_SUPPORT`, `CONFIRM_DESTINATION_ALIGHT`).

### 8. `notifications`
- `SimulatedCall`, `SimulatedSMS`, `Notification` (with `event_key` deduplication and `is_demo` flag).

### 9. `support`
- `SupportRequest`, `SupportMessage`, `SupportStatusHistory` (isolated via `is_demo`).

### 10. `internal_demo` & `rtc`
- `DemoSession`, `DemoMovementEvent`, `DemoEventLog`.
- `RTCProviderSyncLog`.
