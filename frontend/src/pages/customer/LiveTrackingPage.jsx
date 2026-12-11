import React, { useCallback, useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { LocateFixed } from "lucide-react";
import api, { extractErrorMessage } from "../../services/api";
import { useJourneySync } from "../../hooks/useJourneySync";
import { EmptyState, ErrorAlert, LoadingSpinner, StatusBadge } from "../../components/CommonUI";
import BusRouteMap from "../../components/BusRouteMap";

export default function LiveTrackingPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [bookings, setBookings] = useState([]);
  const [selectedJourneyId, setSelectedJourneyId] = useState(searchParams.get("journey_id") || "");
  const [tracking, setTracking] = useState(null);
  const [userCoords, setUserCoords] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    api
      .get("/bookings/")
      .then((res) => {
        const list = res.data || [];
        setBookings(list);
        if (!searchParams.get("journey_id") && list.length > 0) {
          setSelectedJourneyId(String(list[0].journey_id));
        }
      })
      .catch(() => {})
      .finally(() => setLoading(false));
  }, []);

  const fetchTracking = useCallback(async () => {
    if (!selectedJourneyId) return;
    setError("");
    try {
      const res = await api.get(`/tracking/${selectedJourneyId}/`);
      setTracking(res.data);
    } catch (err) {
      setError(extractErrorMessage(err, "Unable to load live tracking."));
    }
  }, [selectedJourneyId]);

  useEffect(() => {
    fetchTracking();
  }, [fetchTracking]);

  useJourneySync({
    journeyId: selectedJourneyId || null,
    enabled: Boolean(selectedJourneyId),
    pollIntervalMs: 4000,
    onEvent: (ev) => {
      if (ev?.type === "tracking_update" || ev?.type === "poll_tick") {
        fetchTracking();
      }
    },
  });

  const requestMyLocation = () => {
    if (!navigator.geolocation) {
      setError("Browser geolocation is not supported in this browser.");
      return;
    }
    navigator.geolocation.getCurrentPosition(
      (pos) => setUserCoords({ lat: pos.coords.latitude, lng: pos.coords.longitude }),
      () => setError("Unable to retrieve browser geolocation permission.")
    );
  };

  if (loading) return <LoadingSpinner label="Loading tracking view..." />;

  return (
    <div>
      <div style={{ display: "flex", flexWrap: "wrap", justifyContent: "space-between", alignItems: "center", gap: "1rem", marginBottom: "1rem" }}>
        <h1 style={{ margin: 0 }}>Live Journey Tracking</h1>
        <div style={{ display: "flex", gap: "0.6rem", flexWrap: "wrap" }}>
          {bookings.length > 0 && (
            <select
              aria-label="Select booked journey"
              className="form-control"
              style={{ width: "auto" }}
              value={selectedJourneyId}
              onChange={(e) => {
                setSelectedJourneyId(e.target.value);
                setSearchParams({ journey_id: e.target.value });
              }}
            >
              {bookings.map((b) => (
                <option key={b.id} value={b.journey_id}>
                  {b.booking_reference} — {b.bus_name}
                </option>
              ))}
            </select>
          )}
          <button type="button" className="btn btn-secondary btn-sm" onClick={requestMyLocation}>
            <LocateFixed size={15} /> Show My Location
          </button>
        </div>
      </div>

      <ErrorAlert message={error} onRetry={fetchTracking} />

      {!selectedJourneyId || !tracking ? (
        <EmptyState
          title="No journey selected for tracking"
          description="Select one of your bookings or open a bus from Search Buses to view route geometry and GPS freshness."
        />
      ) : (
        <div className="grid" style={{ gap: "1rem" }}>
          <div className="card" style={{ display: "flex", flexWrap: "wrap", gap: "1.5rem", alignItems: "center" }}>
            <div>
              <div style={{ fontSize: "0.78rem", color: "var(--text-muted)" }}>STATUS</div>
              <StatusBadge status={tracking.tracking_status} />
            </div>
            <div>
              <div style={{ fontSize: "0.78rem", color: "var(--text-muted)" }}>CURRENT STOP</div>
              <strong>{tracking.current_stop_name || "No GPS ping yet"}</strong>
            </div>
            <div>
              <div style={{ fontSize: "0.78rem", color: "var(--text-muted)" }}>NEXT STOP</div>
              <strong>{tracking.next_stop_name || "--"}</strong>
            </div>
            <div>
              <div style={{ fontSize: "0.78rem", color: "var(--text-muted)" }}>LAST GPS UPDATE</div>
              <strong>{tracking.last_gps_at ? new Date(tracking.last_gps_at).toLocaleTimeString() : "Unavailable"}</strong>
            </div>
          </div>

          <div className="card">
            <BusRouteMap tracking={tracking} height="430px" userCoords={userCoords} />
          </div>
        </div>
      )}
    </div>
  );
}
