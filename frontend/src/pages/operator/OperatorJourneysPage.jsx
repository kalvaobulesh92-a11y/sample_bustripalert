import React, { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import api, { extractErrorMessage } from "../../services/api";
import { EmptyState, ErrorAlert, LoadingSpinner, StatusBadge, SuccessAlert } from "../../components/CommonUI";

export function OperatorJourneysPage() {
  const [journeys, setJourneys] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    api
      .get("/operator/journeys/")
      .then((res) => setJourneys(res.data || []))
      .catch((err) => setError(extractErrorMessage(err)))
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <LoadingSpinner label="Loading operator journeys..." />;

  return (
    <div>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "1rem" }}>
        <h1 style={{ margin: 0 }}>My Journeys</h1>
        <Link to="/operator/journeys/create" className="btn btn-primary">Create Journey</Link>
      </div>
      <ErrorAlert message={error} />
      {journeys.length === 0 ? (
        <EmptyState title="No journeys scheduled" description="Create a journey using your verified buses and approved routes." />
      ) : (
        <div className="grid" style={{ gap: "0.85rem" }}>
          {journeys.map((j) => (
            <div key={j.id} className="card" style={{ display: "flex", flexWrap: "wrap", justifyContent: "space-between", alignItems: "center", gap: "1rem" }}>
              <div>
                <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
                  <strong>{j.service_number} — {j.bus_name}</strong>
                  <StatusBadge status={j.status} />
                  <StatusBadge status={j.eligibility_status} />
                </div>
                <div style={{ color: "var(--text-secondary)", fontSize: "0.9rem" }}>
                  {j.source_stop_name} &rarr; {j.destination_stop_name} ({j.journey_date})
                </div>
              </div>
              <div style={{ display: "flex", gap: "0.5rem" }}>
                <Link to={`/operator/journeys/${j.id}`} className="btn btn-sm btn-secondary">Details</Link>
                <Link to={`/operator/tracking?journey_id=${j.id}`} className="btn btn-sm btn-outline">GPS Tracking</Link>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

export function OperatorJourneyDetailPage() {
  const { id } = useParams();
  const [journey, setJourney] = useState(null);
  const [editForm, setEditForm] = useState(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const loadJourney = useCallback(async () => {
    try {
      const res = await api.get(`/operator/journeys/${id}/`);
      const j = res.data;
      setJourney(j);
      setEditForm({
        journey_name: j.journey_name || "",
        status: j.status,
        base_fare: j.base_fare,
        journey_date: j.journey_date,
        departure_datetime: j.departure_datetime ? j.departure_datetime.slice(0, 16) : "",
        arrival_datetime: j.arrival_datetime ? j.arrival_datetime.slice(0, 16) : "",
      });
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => {
    loadJourney();
  }, [loadJourney]);

  const handleUpdate = async (e) => {
    e.preventDefault();
    setSaving(true);
    setError("");
    setSuccess("");
    try {
      const res = await api.patch(`/operator/journeys/${id}/`, {
        journey_name: editForm.journey_name,
        status: editForm.status,
        base_fare: Number(editForm.base_fare),
        journey_date: editForm.journey_date,
        departure_datetime: new Date(editForm.departure_datetime).toISOString(),
        arrival_datetime: new Date(editForm.arrival_datetime).toISOString(),
      });
      setJourney(res.data);
      setSuccess("Journey details and schedule updated.");
    } catch (err) {
      setError(extractErrorMessage(err, "Failed to update journey."));
    } finally {
      setSaving(false);
    }
  };

  if (loading) return <LoadingSpinner label="Loading journey details..." />;
  if (!journey) return <ErrorAlert message={error || "Journey not found."} />;

  return (
    <div style={{ maxWidth: "820px" }}>
      <Link to="/operator/journeys" className="btn btn-sm btn-outline" style={{ marginBottom: "1rem" }}>Back to Journeys</Link>
      <ErrorAlert message={error} />
      <SuccessAlert message={success} />

      <div className="card" style={{ marginBottom: "1rem" }}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
          <h1 style={{ margin: 0 }}>{journey.journey_name}</h1>
          <StatusBadge status={journey.status} />
        </div>
        <p style={{ color: "var(--text-secondary)" }}>
          Bus: {journey.bus_name} ({journey.registration_number}) &middot; Base Fare: ₹{journey.base_fare}
        </p>
      </div>

      {editForm && (
        <form onSubmit={handleUpdate} className="card" style={{ marginBottom: "1rem" }}>
          <h3 style={{ marginTop: 0 }}>Edit Journey Schedule & Status</h3>
          <div className="grid grid-2">
            <div className="form-group">
              <label className="form-label" htmlFor="ej-name">Journey Name</label>
              <input id="ej-name" className="form-control" value={editForm.journey_name} onChange={(e) => setEditForm({ ...editForm, journey_name: e.target.value })} />
            </div>
            <div className="form-group">
              <label className="form-label" htmlFor="ej-status">Journey Status</label>
              <select id="ej-status" className="form-control" value={editForm.status} onChange={(e) => setEditForm({ ...editForm, status: e.target.value })}>
                <option value="SCHEDULED">Scheduled</option>
                <option value="BOARDING">Boarding</option>
                <option value="IN_TRANSIT">In Transit</option>
                <option value="DELAYED">Delayed</option>
                <option value="COMPLETED">Completed</option>
                <option value="CANCELLED">Cancelled</option>
              </select>
            </div>
          </div>
          <div className="grid grid-3">
            <div className="form-group">
              <label className="form-label" htmlFor="ej-date">Date</label>
              <input id="ej-date" type="date" className="form-control" value={editForm.journey_date} onChange={(e) => setEditForm({ ...editForm, journey_date: e.target.value })} />
            </div>
            <div className="form-group">
              <label className="form-label" htmlFor="ej-dep">Departure</label>
              <input id="ej-dep" type="datetime-local" className="form-control" value={editForm.departure_datetime} onChange={(e) => setEditForm({ ...editForm, departure_datetime: e.target.value })} />
            </div>
            <div className="form-group">
              <label className="form-label" htmlFor="ej-arr">Arrival</label>
              <input id="ej-arr" type="datetime-local" className="form-control" value={editForm.arrival_datetime} onChange={(e) => setEditForm({ ...editForm, arrival_datetime: e.target.value })} />
            </div>
          </div>
          <div className="form-group" style={{ maxWidth: "220px" }}>
            <label className="form-label" htmlFor="ej-fare">Base Fare (₹)</label>
            <input id="ej-fare" type="number" min={0} className="form-control" value={editForm.base_fare} onChange={(e) => setEditForm({ ...editForm, base_fare: e.target.value })} />
          </div>
          <button type="submit" className="btn btn-primary" disabled={saving}>
            {saving ? "Saving..." : "Update Journey"}
          </button>
        </form>
      )}

      <div className="card">
        <h3 style={{ marginTop: 0 }}>Ordered Journey Stops</h3>
        {(journey.stops || []).map((st) => (
          <div key={st.id} style={{ display: "flex", justifyContent: "space-between", padding: "0.5rem 0", borderBottom: "1px solid var(--border-color)" }}>
            <span><strong>#{st.stop_order}</strong> {st.stop_name}</span>
            <span>{st.distance_from_origin_km} km &middot; ₹{st.fare_from_origin}</span>
          </div>
        ))}
      </div>
    </div>
  );
}
