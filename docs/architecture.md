# BusTripAlert — System Architecture

## 1. Overview
BusTripAlert is a Smart Bus Journey Protection and Travel Assistance Platform designed for Hyderabad, Telangana, and expanding to Andhra Pradesh and additional regions. It operates at a ₹0 initial infrastructure budget using open-source tools, browser-based multilingual speech synthesis/recognition for simulated AI calls, OpenStreetMap + Leaflet for mapping, SQLite for local development, and MySQL-compatible production database configuration.

## 2. Logical Architecture & Module Boundaries
- **accounts**: Custom `User` model (`CUSTOMER`, `OPERATOR`, `ADMIN`, `DEMO`), JWT authentication via `djangorestframework-simplejwt`, role-based permissions, `CustomerProfile`, `AdminProfile`, `UserPreferences`, and `AuditLog`.
- **geography**: Verified hierarchy (`State`, `District`, `City`, `Mandal`, `Locality`, `Village`), `BusStop`, `Landmark`, `LocationApproval` (custom pickup workflow), `Route`, and `RouteStop`.
- **fleet**: `Operator` (linked to `OPERATOR` users), `BusType`, `Bus`, and `Seat` (`2+2` and `2+1` layouts).
- **journeys**: `Journey`, `JourneyStop`, `JourneyProviderReference`, flexible partial/space-tolerant search, and strict stop-order validation.
- **bookings**: Transactional `SeatHold` (with expiration), `Booking`, `BookingSeat` (segment-overlap safe), `PaymentSimulation` (explicitly simulated), and `BookingStatusHistory`.
- **tracking**: Provider-independent `VehicleTrackingSession` and `GPSLocation` with live/stale/unavailable tracking status.
- **protection**: Centralized, idempotent backend engine (`ProtectionSession`, `AlertDispatchLog`, `PassengerResponse`) managing boarding alerts (`-4` to `+4` stops, max 9 calls + 9 SMS) and destination alerts (`3km`, `2km`, `at destination`).
- **notifications**: `SimulatedCall`, `SimulatedSMS`, `Notification`, and WebSocket `JourneySyncConsumer` with REST polling fallback.
- **support**: `SupportRequest`, `SupportMessage`, `SupportStatusHistory` with strict production vs. demo isolation.
- **rtc**: Independent, failure-isolated adapters for TGSRTC & APSRTC public route/schedule references (no fabricated endpoints, no official RTC seat availability or fares).
- **internal_demo**: `DEMO`-role protected presentation controller (`DemoSession`, `DemoMovementEvent`, `DemoEventLog`) driving smooth route-geometry movement and synchronized multi-passenger alerts without leaking PII or corrupting production records.

## 3. Real-Time Synchronization Flow
1. REST APIs serve as the authoritative source of truth.
2. When GPS or Demo state advances, `tracking` updates `VehicleTrackingSession` and triggers `protection.services.evaluate_journey_protection(journey)`.
3. Protection events create `SimulatedCall`, `SimulatedSMS`, and `Notification` records idempotently using `AlertDispatchLog` unique constraints.
4. Events broadcast over Django Channels groups (`journey_<id>` and `user_<id>`); frontend subscribes via WebSocket with automatic REST polling fallback when WebSockets are unavailable.
