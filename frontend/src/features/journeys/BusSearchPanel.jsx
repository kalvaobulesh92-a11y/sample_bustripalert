import React, { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { ArrowRight, Bus, Clock, MapPin, Search, ShieldCheck } from "lucide-react";
import api, { extractErrorMessage } from "../../services/api";
import { EmptyState, ErrorAlert, LoadingSpinner, StatusBadge } from "../../components/CommonUI";

export default function BusSearchPanel({ baseDetailPath = "/customer/buses", allowBooking = true }) {
  const navigate = useNavigate();
  const [sources, setSources] = useState([]);
  const [destinations, setDestinations] = useState([]);
  const [sourceId, setSourceId] = useState("");
  const [destinationId, setDestinationId] = useState("");
  const [sourceFilter, setSourceFilter] = useState("");
  const [destinationFilter, setDestinationFilter] = useState("");
  const [syncingDestinations, setSyncingDestinations] = useState(false);
  const [date, setDate] = useState("");
  const [queryText, setQueryText] = useState("");
  const [statusFilter, setStatusFilter] = useState("ALL");
  const [providerFilter, setProviderFilter] = useState("ALL");
  const [results, setResults] = useState([]);
  const [loadingLocations, setLoadingLocations] = useState(true);
  const [searching, setSearching] = useState(false);
  const [error, setError] = useState("");
  const [validationHint, setValidationHint] = useState("");

  useEffect(() => {
    let active = true;
    setLoadingLocations(true);
    api
      .get("/journeys/locations/")
      .then((res) => {
        if (!active) return;
        setSources(res.data.sources || []);
        setDestinations(res.data.destinations || []);
      })
      .catch((err) => {
        if (active) setError(extractErrorMessage(err, "Unable to load verified bus stops."));
      })
      .finally(() => {
        if (active) setLoadingLocations(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const handleSourceChange = async (newSourceId) => {
    setSourceId(newSourceId);
    setValidationHint("");
    setError("");
    setSyncingDestinations(true);
    if (destinationId && String(newSourceId) === String(destinationId)) {
      setDestinationId("");
      setValidationHint("Destination cleared because source and destination must be different.");
    }
    try {
      const url = newSourceId
        ? `/journeys/locations/?source_stop_id=${encodeURIComponent(newSourceId)}`
        : "/journeys/locations/";
      const res = await api.get(url);
      const validDests = res.data.destinations || [];
      setDestinations(validDests);
      if (destinationId && !validDests.some((d) => String(d.id) === String(destinationId))) {
        setDestinationId("");
        setValidationHint("Destination cleared because it does not follow the selected source stop in route order.");
      }
    } catch (err) {
      setError(extractErrorMessage(err, "Could not refresh valid destination stops."));
    } finally {
      setSyncingDestinations(false);
    }
  };

  const normalizeLoc = (val) => String(val || "").toLowerCase().replace(/[^a-z0-9]/g, "");

  const matchesStopFilter = (stop, filterVal) => {
    const raw = filterVal.trim().toLowerCase();
    if (!raw) return true;
    const norm = normalizeLoc(raw);
    const aliases = Array.isArray(stop.aliases) ? stop.aliases : [];
    return (
      stop.name.toLowerCase().includes(raw) ||
      (stop.city_name || "").toLowerCase().includes(raw) ||
      (stop.district_name || "").toLowerCase().includes(raw) ||
      (stop.code || "").toLowerCase().includes(raw) ||
      aliases.some((a) => a.toLowerCase().includes(raw) || (norm && normalizeLoc(a).includes(norm))) ||
      (norm && normalizeLoc(stop.name).includes(norm))
    );
  };

  const filteredSources = sources.filter((s) => matchesStopFilter(s, sourceFilter));

  const filteredDestinations = destinations.filter((d) => matchesStopFilter(d, destinationFilter));

  const runSearch = useCallback(
    async (e) => {
      e?.preventDefault?.();
      setError("");
      setValidationHint("");
      if (sourceId && destinationId && sourceId === destinationId) {
        setError("Source and destination stops must be different.");
        return;
      }
      setSearching(true);
      try {
        const params = new URLSearchParams();
        if (sourceId) params.set("source_stop_id", sourceId);
        if (destinationId) params.set("destination_stop_id", destinationId);
        if (date) params.set("date", date);
        if (queryText.trim()) params.set("q", queryText.trim());
        params.set("status", statusFilter);
        params.set("provider", providerFilter);

        const res = await api.get(`/journeys/search/?${params.toString()}`);
        setResults(res.data.results || []);
      } catch (err) {
        setError(extractErrorMessage(err, "Bus search failed."));
      } finally {
        setSearching(false);
      }
    },
    [sourceId, destinationId, date, queryText, statusFilter, providerFilter]
  );

  useEffect(() => {
    if (!syncingDestinations) {
      runSearch();
    }
  }, [statusFilter, providerFilter, syncingDestinations, runSearch]);

  const handleSelectJourney = (journey) => {
    const qs = new URLSearchParams();
    if (sourceId) qs.set("source_stop_id", sourceId);
    if (destinationId) qs.set("destination_stop_id", destinationId);
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    if (allowBooking) {
      navigate(`${baseDetailPath}/${journey.id}${suffix}`);
    } else {
      navigate(`/login`, { state: { from: { pathname: `/customer/buses/${journey.id}`, search: suffix } } });
    }
  };

  return (
    <div>
      <form onSubmit={runSearch} className="card" style={{ marginBottom: "1.25rem" }}>
        <div className="grid grid-4" style={{ alignItems: "end" }}>
          <div className="form-group" style={{ marginBottom: 0 }}>
            <label className="form-label" htmlFor="search-source">
              Verified Source Stop
            </label>
            <input
              type="text"
              aria-label="Filter source stops"
              className="form-control"
              style={{ marginBottom: "0.35rem", fontSize: "0.84rem", padding: "0.4rem 0.65rem" }}
              placeholder="Filter source (e.g. MGBS, Miyapur)..."
              value={sourceFilter}
              onChange={(e) => setSourceFilter(e.target.value)}
            />
            <select
              id="search-source"
              className="form-control"
              value={sourceId}
              disabled={loadingLocations}
              onChange={(e) => handleSourceChange(e.target.value)}
            >
              <option value="">All Verified Sources</option>
              {filteredSources.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.name} ({s.city_name || s.district_name})
                </option>
              ))}
            </select>
          </div>

          <div className="form-group" style={{ marginBottom: 0 }}>
            <label className="form-label" htmlFor="search-destination">
              Valid Destination Stop
            </label>
            <input
              type="text"
              aria-label="Filter destination stops"
              className="form-control"
              style={{ marginBottom: "0.35rem", fontSize: "0.84rem", padding: "0.4rem 0.65rem" }}
              placeholder="Filter destination (e.g. Vijayawada)..."
              value={destinationFilter}
              onChange={(e) => setDestinationFilter(e.target.value)}
            />
            <select
              id="search-destination"
              className="form-control"
              value={destinationId}
              disabled={loadingLocations || syncingDestinations}
              onChange={(e) => {
                setDestinationId(e.target.value);
                setValidationHint("");
              }}
            >
              <option value="">All Valid Destinations</option>
              {filteredDestinations.map((d) => (
                <option key={d.id} value={d.id}>
                  {d.name} ({d.city_name || d.district_name})
                </option>
              ))}
            </select>
          </div>

          <div className="form-group" style={{ marginBottom: 0 }}>
            <label className="form-label" htmlFor="search-date">
              Journey Date
            </label>
            <input
              id="search-date"
              type="date"
              className="form-control"
              value={date}
              onChange={(e) => setDate(e.target.value)}
            />
          </div>

          <div className="form-group" style={{ marginBottom: 0 }}>
            <label className="form-label" htmlFor="search-text">
              Bus / Reg No / Service / Fleet
            </label>
            <input
              id="search-text"
              type="text"
              className="form-control"
              placeholder="e.g. TS09UB4501, BTA101, TGSRTC..."
              value={queryText}
              onChange={(e) => setQueryText(e.target.value)}
            />
          </div>
        </div>

        <div style={{ display: "flex", flexWrap: "wrap", justifyContent: "space-between", alignItems: "center", gap: "0.75rem", marginTop: "1rem" }}>
          <div style={{ display: "flex", flexWrap: "wrap", gap: "0.5rem" }}>
            {[
              { id: "ALL", label: "All Buses" },
              { id: "RUNNING", label: "Running Now" },
              { id: "UPCOMING", label: "Upcoming" },
            ].map((f) => (
              <button
                key={f.id}
                type="button"
                className={`btn btn-sm ${statusFilter === f.id ? "btn-dark" : "btn-outline"}`}
                onClick={() => setStatusFilter(f.id)}
              >
                {f.label}
              </button>
            ))}

            <select
              aria-label="Filter by provider"
              className="form-control"
              style={{ width: "auto", padding: "0.35rem 0.65rem", fontSize: "0.84rem" }}
              value={providerFilter}
              onChange={(e) => setProviderFilter(e.target.value)}
            >
              <option value="ALL">All Providers</option>
              <option value="PRIVATE_OPERATOR">Private Operators (Bookable)</option>
              <option value="TGSRTC_REF">TGSRTC References</option>
              <option value="APSRTC_REF">APSRTC References</option>
            </select>
          </div>

          <button type="submit" className="btn btn-primary" disabled={searching}>
            <Search size={16} /> {searching ? "Searching..." : "Search Buses"}
          </button>
        </div>

        {validationHint && (
          <div className="alert-banner info" style={{ marginTop: "0.75rem" }}>
            {validationHint}
          </div>
        )}
      </form>

      <ErrorAlert message={error} onRetry={runSearch} />

      {searching ? (
        <LoadingSpinner label="Finding verified buses..." />
      ) : results.length === 0 ? (
        <EmptyState
          title="No matching verified journeys found"
          description="Try clearing the date filter, selecting a different verified source/destination pair, or searching by partial bus or service number."
        />
      ) : (
        <div className="grid" style={{ gap: "1rem" }}>
          {results.map((j) => (
            <div key={j.id} className="card" style={{ display: "flex", flexWrap: "wrap", justifyContent: "space-between", alignItems: "center", gap: "1rem" }}>
              <div style={{ flex: "1 1 340px" }}>
                <div style={{ display: "flex", alignItems: "center", gap: "0.5rem", flexWrap: "wrap", marginBottom: "0.4rem" }}>
                  <Bus size={18} style={{ color: "var(--brand-primary)" }} />
                  <strong style={{ fontSize: "1.06rem" }}>{j.bus_name}</strong>
                  <span className="badge badge-neutral">{j.registration_number}</span>
                  <StatusBadge status={j.status} />
                  {j.is_bookable ? (
                    <span className="badge badge-success">
                      <ShieldCheck size={12} /> Protected & Bookable
                    </span>
                  ) : (
                    <span className="badge badge-warning">{j.source_provider.replace("_", " ")} (Reference Only)</span>
                  )}
                </div>

                <div style={{ color: "var(--text-secondary)", fontSize: "0.9rem", marginBottom: "0.35rem" }}>
                  <strong>{j.operator_name}</strong> &middot; Service: <code>{j.service_number}</code> &middot; Layout: {j.seat_layout_type}
                </div>

                <div style={{ display: "flex", alignItems: "center", gap: "0.6rem", flexWrap: "wrap", fontSize: "0.9rem" }}>
                  <span style={{ display: "inline-flex", alignItems: "center", gap: "0.25rem" }}>
                    <MapPin size={15} /> {j.source_stop_name}
                  </span>
                  <ArrowRight size={15} />
                  <span>{j.destination_stop_name}</span>
                  <span style={{ color: "var(--text-muted)", display: "inline-flex", alignItems: "center", gap: "0.25rem" }}>
                    <Clock size={14} /> {new Date(j.departure_datetime).toLocaleString()}
                  </span>
                </div>
              </div>

              <div style={{ textAlign: "right", minWidth: "180px" }}>
                {j.is_bookable ? (
                  <>
                    <div style={{ fontSize: "1.25rem", fontWeight: 800 }}>₹{j.segment_fare ?? j.base_fare}</div>
                    <div style={{ fontSize: "0.82rem", color: "var(--text-muted)", marginBottom: "0.55rem" }}>
                      {j.available_seats_count} seats available
                    </div>
                    <button type="button" className="btn btn-primary btn-sm" onClick={() => handleSelectJourney(j)}>
                      {allowBooking ? "View Details & Select Seat" : "Sign In to Book & Protect"}
                    </button>
                  </>
                ) : (
                  <>
                    <div style={{ fontSize: "0.82rem", color: "var(--text-muted)", marginBottom: "0.55rem" }}>
                      Official RTC seats/fares not hosted on BusTripAlert
                    </div>
                    {allowBooking && (
                      <button type="button" className="btn btn-outline btn-sm" onClick={() => handleSelectJourney(j)}>
                        View Route Reference
                      </button>
                    )}
                  </>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
