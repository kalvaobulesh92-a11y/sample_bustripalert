import React, { useCallback, useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import api, { extractErrorMessage } from "../../services/api";
import { ErrorAlert, LoadingSpinner } from "../../components/CommonUI";
import BusRouteMap from "../../components/BusRouteMap";

export default function OperatorCreateJourneyPage() {
  const navigate = useNavigate();
  const [buses, setBuses] = useState([]);
  const [routes, setRoutes] = useState([]);
  const [selectedRouteId, setSelectedRouteId] = useState("");
  const [routeStops, setRouteStops] = useState([]);
  const [selectedStopIds, setSelectedStopIds] = useState([]);
  const [routeFilter, setRouteFilter] = useState("");
  const [loadingStops, setLoadingStops] = useState(false);
  const [routeError, setRouteError] = useState("");
  const [form, setForm] = useState({
    bus_id: "",
    service_number: "",
    journey_name: "",
    journey_date: new Date().toISOString().slice(0, 10),
    departure_datetime: "",
    arrival_datetime: "",
    base_fare: 450,
  });
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  const loadRouteStops = useCallback(async (routeId) => {
    setRouteError("");
    setRouteStops([]);
    setSelectedStopIds([]);
    if (!routeId) return;

    setLoadingStops(true);
    try {
      const response = await api.get(`/geography/routes/${routeId}/stops/`);
      const orderedStops = response.data || [];
      setRouteStops(orderedStops);
      setSelectedStopIds(orderedStops.map((stop) => stop.bus_stop_id));
    } catch (err) {
      setRouteError(extractErrorMessage(err, "Unable to load ordered stops for this route."));
    } finally {
      setLoadingStops(false);
    }
  }, []);

  useEffect(() => {
    let active = true;
    Promise.all([api.get("/operator/buses/"), api.get("/geography/routes/")])
      .then(async ([bRes, rRes]) => {
        if (!active) return;
        const bList = (bRes.data?.results || bRes.data || []).filter((b) => b.is_active && b.verification_status === "VERIFIED");
        const rList = rRes.data || [];
        setBuses(bList);
        setRoutes(rList);
        if (bList.length > 0) setForm((p) => ({ ...p, bus_id: String(bList[0].id) }));
        if (rList.length > 0) {
          setSelectedRouteId(String(rList[0].id));
          await loadRouteStops(rList[0].id);
        }
      })
      .catch((err) => {
        if (active) setError(extractErrorMessage(err));
      })
      .finally(() => setLoading(false));
    return () => {
      active = false;
    };
  }, [loadRouteStops]);

  const currentRoute = routes.find((r) => String(r.id) === String(selectedRouteId));
  const visibleRoutes = useMemo(() => {
    const query = routeFilter.trim().toLowerCase();
    if (!query) return routes;
    const matches = routes.filter((route) =>
      [
        route.code,
        route.name,
        route.origin_name,
        route.origin_city_name,
        route.origin_state_name,
        route.destination_name,
        route.destination_city_name,
        route.destination_state_name,
      ]
        .filter(Boolean)
        .some((value) => value.toLowerCase().includes(query))
    );
    if (currentRoute && !matches.some((route) => route.id === currentRoute.id)) {
      return [currentRoute, ...matches];
    }
    return matches;
  }, [currentRoute, routeFilter, routes]);

  const handleRouteChange = (rId) => {
    setSelectedRouteId(rId);
    loadRouteStops(rId);
  };

  const toggleStop = (busStopId) => {
    setSelectedStopIds((prev) => {
      if (prev.includes(busStopId)) {
        return prev.filter((id) => id !== busStopId);
      }
      // Always keep stops in approved route order
      const routeOrder = routeStops.map((stop) => stop.bus_stop_id);
      return routeOrder.filter((id) => prev.includes(id) || id === busStopId);
    });
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    if (routeStops.length < 2 || selectedStopIds.length < 2) {
      setError("Please select at least two ordered stops (source and destination).");
      return;
    }
    setSubmitting(true);
    try {
      await api.post("/operator/journeys/", {
        bus_id: Number(form.bus_id),
        route_id: Number(selectedRouteId),
        service_number: form.service_number,
        journey_name: form.journey_name,
        journey_date: form.journey_date,
        departure_datetime: new Date(form.departure_datetime).toISOString(),
        arrival_datetime: new Date(form.arrival_datetime).toISOString(),
        base_fare: Number(form.base_fare),
        stop_ids: selectedStopIds,
      });
      navigate("/operator/journeys");
    } catch (err) {
      setError(extractErrorMessage(err, "Failed to create journey."));
    } finally {
      setSubmitting(false);
    }
  };

  if (loading) return <LoadingSpinner label="Loading approved routes & fleet..." />;

  return (
    <div style={{ maxWidth: "780px" }}>
      <h1 style={{ marginTop: 0 }}>Create Verified Journey</h1>
      <ErrorAlert message={error} />
      <form onSubmit={handleSubmit} className="card">
        <div className="grid grid-2">
          <div className="form-group">
            <label className="form-label" htmlFor="cj-bus">Verified Active Bus</label>
            <select id="cj-bus" className="form-control" required value={form.bus_id} onChange={(e) => setForm({ ...form, bus_id: e.target.value })}>
              <option value="">Select Bus</option>
              {buses.map((b) => (
                <option key={b.id} value={b.id}>
                  {b.bus_name} ({b.registration_number})
                </option>
              ))}
            </select>
          </div>
          <div className="form-group">
            <label className="form-label" htmlFor="cj-route">Approved Route</label>
            <input
              type="search"
              className="form-control"
              aria-label="Search approved routes"
              placeholder="Search route code, name, origin or destination"
              value={routeFilter}
              onChange={(e) => setRouteFilter(e.target.value)}
              style={{ marginBottom: "0.35rem" }}
            />
            <select
              id="cj-route"
              className="form-control"
              required
              value={selectedRouteId}
              disabled={routes.length === 0 || loadingStops}
              onChange={(e) => handleRouteChange(e.target.value)}
            >
              <option value="">Select an approved route</option>
              {visibleRoutes.map((r) => (
                <option key={r.id} value={r.id}>
                  {r.code} — {r.origin_city_name || r.origin_name} → {r.destination_city_name || r.destination_name} ({r.name})
                </option>
              ))}
            </select>
            {routes.length === 0 && <p role="status">No active approved routes are currently available.</p>}
            {routeFilter && visibleRoutes.length === 0 && <p role="status">No approved routes match this search.</p>}
          </div>
        </div>

        {currentRoute && (
          <div className="form-group">
            <p>
              {currentRoute.origin_name} ({currentRoute.origin_state_name}) → {currentRoute.destination_name} ({currentRoute.destination_state_name})
            </p>
            <p>
              Route geometry: {String(currentRoute.geometry_status || "UNVERIFIED").toLowerCase()}
              {currentRoute.route_data_source_name ? ` · Source: ${currentRoute.route_data_source_name}` : " · No route-specific source recorded"}
            </p>
            {currentRoute.source_url && <a href={currentRoute.source_url} target="_blank" rel="noreferrer">View route data source</a>}
          </div>
        )}

        <div className="grid grid-2">
          <div className="form-group">
            <label className="form-label" htmlFor="cj-svc">Service Number</label>
            <input id="cj-svc" className="form-control" placeholder="e.g. BTA-HYD-VJA-405" value={form.service_number} onChange={(e) => setForm({ ...form, service_number: e.target.value })} />
          </div>
          <div className="form-group">
            <label className="form-label" htmlFor="cj-name">Journey Title (optional)</label>
            <input id="cj-name" className="form-control" value={form.journey_name} onChange={(e) => setForm({ ...form, journey_name: e.target.value })} />
          </div>
        </div>

        <div className="grid grid-3">
          <div className="form-group">
            <label className="form-label" htmlFor="cj-date">Journey Date</label>
            <input id="cj-date" type="date" className="form-control" required value={form.journey_date} onChange={(e) => setForm({ ...form, journey_date: e.target.value })} />
          </div>
          <div className="form-group">
            <label className="form-label" htmlFor="cj-dep">Departure Date & Time</label>
            <input id="cj-dep" type="datetime-local" className="form-control" required value={form.departure_datetime} onChange={(e) => setForm({ ...form, departure_datetime: e.target.value })} />
          </div>
          <div className="form-group">
            <label className="form-label" htmlFor="cj-arr">Planned Arrival</label>
            <input id="cj-arr" type="datetime-local" className="form-control" required value={form.arrival_datetime} onChange={(e) => setForm({ ...form, arrival_datetime: e.target.value })} />
          </div>
        </div>

        <div className="form-group">
          <label className="form-label" htmlFor="cj-fare">Base End-to-End Fare (₹)</label>
          <input id="cj-fare" type="number" min={0} className="form-control" required value={form.base_fare} onChange={(e) => setForm({ ...form, base_fare: e.target.value })} />
        </div>

        <div className="form-group">
          <span className="form-label">Select Ordered Stops from Approved Route ({selectedStopIds.length} selected)</span>
          <ErrorAlert message={routeError} />
          {loadingStops ? (
            <LoadingSpinner label="Loading route stops..." />
          ) : routeStops.length === 0 ? (
            <p role="status">Select a route with approved ordered stops to continue.</p>
          ) : (
            <>
              {currentRoute && (
                <BusRouteMap
                  routePreview={{
                    stops: routeStops,
                    geometry: currentRoute.geometry,
                    geometry_status: currentRoute.geometry_status,
                  }}
                  height="300px"
                />
              )}
          <div style={{ display: "grid", gap: "0.45rem", marginTop: "0.35rem" }}>
            {routeStops.map((st) => (
              <label key={st.id} style={{ display: "flex", alignItems: "center", gap: "0.55rem", padding: "0.45rem 0.65rem", background: "var(--bg-subtle)", borderRadius: "8px" }}>
                <input
                  type="checkbox"
                  checked={selectedStopIds.includes(st.bus_stop_id)}
                  onChange={() => toggleStop(st.bus_stop_id)}
                />
                <strong>#{st.stop_order}</strong> {st.stop_name} ({st.city_name || st.state_name})
                {st.latitude && st.longitude
                  ? ` · ${st.latitude}, ${st.longitude}`
                  : " · GPS unavailable"}
              </label>
            ))}
          </div>
            </>
          )}
        </div>

        <button type="submit" className="btn btn-primary" disabled={submitting || loadingStops || !selectedRouteId}>
          {submitting ? "Creating Journey..." : "Create Journey"}
        </button>
      </form>
    </div>
  );
}
