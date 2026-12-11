# BusTripAlert — Never Miss Your Bus Again!

**BusTripAlert** is a Smart Bus Journey Protection and Travel Assistance Platform designed to protect passengers from search to destination completion:

**Search → Select Bus → Book Seat → Boarding Protection → Live Journey Tracking → Destination Protection → Journey Completion**

## Key Capabilities
- **Role-Based Platform**: Public Website, Customer Dashboard, Operator Dashboard, Admin Dashboard, and protected Internal Demo Control Dashboard.
- **Verified Geography & Route Ordering**: Real Hyderabad, Telangana, and Andhra Pradesh bus stops, directional ordered route stops, and Admin-reviewed operator custom pickup points.
- **Transactional Seat Integrity**: Segment-overlap validation, temporary seat holds, double-booking prevention, and explicitly simulated checkout (`₹0` test mode).
- **Idempotent Journey Protection Engine**: Boarding alerts (`-4` to `+4` stops, max 9 simulated calls & 9 SMS), passenger actions (`I AM IN THE BUS`, `I AM COMING`, `I MISSED THE BUS`, `CANCEL REMINDERS`, `PAUSE ALERTS`, `HUMAN SUPPORT`), and destination alerts (`3 km`, `2 km`, arrival).
- **Simulated AI Voice Calls & SMS**: Multilingual browser-based call screen with Web Speech API playback/recognition in English (`en`), Telugu (`te`), Hindi (`hi`), and Urdu (`ur`).
- **Provider-Independent Tracking**: Leaflet + OpenStreetMap displaying honest `LIVE`, `STALE`, or `UNAVAILABLE` GPS states.
- **APSRTC & TGSRTC Reference Adapters**: Independent, failure-isolated adapters displaying route/schedule references with clear attribution (never claiming unverified APIs or scraping official RTC seat availability/fares).

## Installation & Local Development

### Windows PowerShell
```powershell
# 1. Backend setup
Copy-Item .env.example .env
python backend\manage.py migrate
python backend\manage.py seed_platform_data
python backend\manage.py runserver 0.0.0.0:8000

# (Or ASGI WebSocket server with Daphne)
cd backend; daphne -b 0.0.0.0 -p 8000 config.asgi:application

# 2. Frontend setup (in a second terminal)
cd frontend
npm install
npm run dev
```

### Standard Unix/macOS Terminal
```bash
cp .env.example .env
python3 backend/manage.py migrate
python3 backend/manage.py seed_platform_data
python3 backend/manage.py runserver 0.0.0.0:8000

cd frontend && npm install && npm run dev
```

## Role Workflows
1. **Customer**: Register at `/register`, search verified source/destination stops at `/customer/search`, lock seats, confirm simulated payment, monitor live map at `/customer/tracking`, and respond to simulated protection calls/SMS.
2. **Operator**: Sign in with an `OPERATOR` account, add `2+2`/`2+1` buses in `/operator/fleet`, request custom pickup stops in `/operator/profile`, schedule journeys on approved routes in `/operator/journeys/create`, and submit authorized GPS pings in `/operator/tracking`.
3. **Admin**: Sign in with an `ADMIN` account to verify operators/buses, approve/reject custom pickup coordinates, manage journey eligibility, answer support tickets, and inspect immutable `AuditLog` entries.
4. **Internal Demo (`DEMO` role only)**: Sign in with a `DEMO` account to open `/internal-demo`, select an eligible verified private journey, and step the bus smoothly along stored route geometry while customers see synchronized movement and private alerts.

## Environment Variable Reference
See [.env.example](.env.example) and [docs/deployment.md](docs/deployment.md).

## Documentation Index
- [Architecture](docs/architecture.md)
- [Database Design](docs/database-design.md)
- [API Documentation](docs/api-documentation.md)
- [Testing Guide](docs/testing.md)
- [Deployment Guide](docs/deployment.md)

## Troubleshooting
- **Destination dropdown clears after changing Source**: Expected behavior — only verified stops strictly downstream of the selected source stop are valid destinations.
- **WebSockets unavailable locally**: The frontend automatically falls back to REST polling every 4 seconds (`useJourneySync.js`), and Channels uses `InMemoryChannelLayer` when `REDIS_URL` is blank.
- **Seeded Dev Accounts**: See [docs/testing.md](docs/testing.md).
