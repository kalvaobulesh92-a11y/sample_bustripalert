# Production checklist

- [ ] Use a private, rotated `DJANGO_SECRET_KEY`; keep secrets out of source control and frontend variables.
- [ ] Use persistent PostgreSQL with automated backups and a tested recovery process.
- [ ] Set `DEBUG=false`, narrow allowed hosts, and configure exact HTTPS CORS/CSRF origins.
- [ ] Run migrations and `collectstatic`; verify `/health/` and Django Admin.
- [ ] Create and verify trusted source data; no sample bus or RTC data is provided.
- [ ] Test customer isolation, operator ownership, seat conflict and cancellation rules.
- [ ] Confirm payment and all calls/SMS remain simulated until authorized providers are implemented.
- [ ] Review logging, rate limits, privacy retention and incident response.
- [ ] Verify authorized, current RTC data and any live-GPS provider separately; complete remaining journey-protection, support, demo and deployment acceptance work before production launch.
