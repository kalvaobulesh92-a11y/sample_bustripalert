import React, { useCallback, useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import api, { extractErrorMessage } from "../../services/api";
import { ErrorAlert, LoadingSpinner, StatusBadge, SuccessAlert } from "../../components/CommonUI";
import BusRouteMap from "../../components/BusRouteMap";

export default function OperatorTrackingPage() {
  const [searchParams] = useSearchParams();
  const [journeys, setJourneys] = useState([]);
  const [selectedId, setSelectedId] = useState(searchParams.get("journey_id") || "");
  const [tracking, setTracking] = useState(null);
  const [coords, setCoords] = useState({ latitude: "", longitude: "", speed_kmh: "45" });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  useEffect(() => {
    api
      .get("/operator/journeys/")
      .then((res) => {
        const list = res.data || [];
        setJourneys(list);
        if (!searchParams.get("journey_id") && list.length > 0) {
          setSelectedId(String(list[0].id));
        }
      })
      .finally(() => setLoading(false));
  }, []);

  const loadTracking = useCallback(async () => {
    if (!selectedId) return;
    try {
      const res = await api.get(`/tracking/${selectedId}/`);
      setTracking(res.data);
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  }, [selectedId]);

  useEffect(() => {
    loadTracking();
  }, [loadTracking]);

  const submitGPS = async (e) => {
    e.preventDefault();
    setError("");
    setSuccess("");
    try {
      const res = await api.post(`/tracking/${selectedId}/ingest/`, {
        latitude: Number(coords.latitude),
        longitude: Number(coords.longitude),
        speed_kmh: Number(coords.speed_kmh) || null,
      });
      setTracking(res.data);
      setSuccess("Authorized vehicle GPS ping ingested and passenger protection evaluated.");
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  const useBrowserGPS = () => {
    if (!navigator.geolocation) {
      setError("Browser geolocation unavailable.");
      return;
    }
    navigator.geolocation.getCurrentPosition(
      (pos) =>
        setCoords((p) => ({
          ...p,
          latitude: pos.coords.latitude.toFixed(6),
          longitude: pos.coords.longitude.toFixed(6),
        })),
      () => setError("Unable to obtain browser geolocation.")
    );
  };

  if (loading) return <LoadingSpinner label="Loading operator tracking..." />;

  return (
    <div>
      <h1 style={{ marginTop: 0 }}>Operator GPS & Live Tracking</h1>
      <ErrorAlert message={error} />
      <SuccessAlert message={success} />

      <div className="form-group" style={{ maxWidth: "420px" }}>
        <label className="form-label" htmlFor="op-track-j">Select Journey</label>
        <select id="op-track-j" className="form-control" value={selectedId} onChange={(e) => setSelectedId(e.target.value)}>
          {journeys.map((j) => (
            <option key={j.id} value={j.id}>
              {j.service_number} — {j.bus_name} ({j.journey_date})
            </option>
          ))}
        </select>
      </div>

      {tracking && (
        <div className="grid grid-2" style={{ alignItems: "start" }}>
          <div className="card">
            <h3 style={{ marginTop: 0 }}>Authorized GPS Telemetry</h3>
            <p>Status: <StatusBadge status={tracking.tracking_status} /></p>
            <form onSubmit={submitGPS}>
              <div className="grid grid-2">
                <div className="form-group">
                  <label className="form-label" htmlFor="gps-lat">Latitude</label>
                  <input id="gps-lat" className="form-control" required value={coords.latitude} onChange={(e) => setCoords({ ...coords, latitude: e.target.value })} />
                </div>
                <div className="form-group">
                  <label className="form-label" htmlFor="gps-lng">Longitude</label>
                  <input id="gps-lng" className="form-control" required value={coords.longitude} onChange={(e) => setCoords({ ...coords, longitude: e.target.value })} />
                </div>
              </div>
              <div className="form-group">
                <label className="form-label" htmlFor="gps-spd">Speed (km/h)</label>
                <input id="gps-spd" className="form-control" value={coords.speed_kmh} onChange={(e) => setCoords({ ...coords, speed_kmh: e.target.value })} />
              </div>
              <div style={{ display: "flex", gap: "0.5rem", flexWrap: "wrap" }}>
                <button type="button" className="btn btn-secondary" onClick={useBrowserGPS}>Use Browser GPS</button>
                <button type="submit" className="btn btn-primary">Send GPS Update</button>
              </div>
            </form>
          </div>

          <div className="card">
            <BusRouteMap tracking={tracking} height="380px" />
          </div>
        </div>
      )}
    </div>
  );
}
