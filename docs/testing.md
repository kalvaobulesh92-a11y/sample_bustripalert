# BusTripAlert — Testing Guide

## 1. Backend Verification (Windows PowerShell)
```powershell
python backend\manage.py check
python backend\manage.py migrate
python backend\manage.py test tests -v 2
```

## 2. Frontend Verification (Windows PowerShell)
```powershell
cd frontend
npm test
npm run lint
npm run build
```

## 3. Seeded Development Accounts
Run `python backend\manage.py seed_platform_data` (default seed password `BusTrip@2026` or override via `DEV_SEED_PASSWORD` env var):
- **Customer**: `customer@bustripalert.in` / `ravi@bustripalert.in`
- **Operator**: `operator@bustripalert.in`
- **Admin**: `admin@bustripalert.in`
- **Internal Demo**: `demo@bustripalert.in`

## 4. Known Limitations
- Live cloud deployment to Vercel/Render requires external accounts and database provisioning (not executed from local workspace).
- APSRTC and TGSRTC integrations operate as reference-only adapters; official unauthenticated real-time RTC booking/seat APIs are not claimed or scraped.
- Calls and SMS are browser/platform simulated at ₹0 operating cost.
