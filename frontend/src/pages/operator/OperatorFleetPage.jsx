import React, { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import api, { extractErrorMessage } from "../../services/api";
import { ConfirmDialog, EmptyState, ErrorAlert, LoadingSpinner, StatusBadge, SuccessAlert } from "../../components/CommonUI";

export default function OperatorFleetPage() {
  const [buses, setBuses] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [deleteTarget, setDeleteTarget] = useState(null);

  const load = useCallback(async () => {
    try {
      const res = await api.get("/operator/buses/");
      setBuses(res.data?.results || res.data || []);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const toggleActive = async (busId) => {
    try {
      await api.post(`/operator/buses/${busId}/toggle-active/`);
      load();
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  const confirmDelete = async () => {
    if (!deleteTarget) return;
    try {
      await api.delete(`/operator/buses/${deleteTarget.id}/`);
      setSuccess(`Bus ${deleteTarget.bus_name} removed/deactivated.`);
      setDeleteTarget(null);
      load();
    } catch (err) {
      setError(extractErrorMessage(err));
      setDeleteTarget(null);
    }
  };

  if (loading) return <LoadingSpinner label="Loading fleet..." />;

  return (
    <div>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "1rem" }}>
        <h1 style={{ margin: 0 }}>My Fleet</h1>
        <Link to="/operator/fleet/add" className="btn btn-primary">Add Bus</Link>
      </div>
      <ErrorAlert message={error} onRetry={load} />
      <SuccessAlert message={success} />

      {buses.length === 0 ? (
        <EmptyState
          title="No buses in your fleet"
          description="Register a bus with 2+2 or 2+1 seat layout to start scheduling journeys."
          action={<Link to="/operator/fleet/add" className="btn btn-primary">Add First Bus</Link>}
        />
      ) : (
        <div className="grid grid-2">
          {buses.map((b) => (
            <div key={b.id} className="card">
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "0.4rem" }}>
                <strong>{b.bus_name}</strong>
                <div style={{ display: "flex", gap: "0.4rem" }}>
                  <StatusBadge status={b.verification_status} />
                  <StatusBadge status={b.is_active ? "LIVE" : "PAUSED"} />
                </div>
              </div>
              <p style={{ margin: "0.25rem 0", color: "var(--text-secondary)", fontSize: "0.9rem" }}>
                Bus No: <strong>{b.bus_number}</strong> &middot; Reg: <strong>{b.registration_number}</strong>
              </p>
              <p style={{ margin: "0.25rem 0 0.8rem", color: "var(--text-muted)", fontSize: "0.86rem" }}>
                Layout: {b.seat_layout_type} &middot; Total Seats: {b.total_seats} ({(b.seats || []).length} configured)
              </p>
              <div style={{ display: "flex", gap: "0.5rem", flexWrap: "wrap" }}>
                <Link to={`/operator/fleet/${b.id}`} className="btn btn-sm btn-secondary">Details</Link>
                <Link to={`/operator/fleet/${b.id}/edit`} className="btn btn-sm btn-outline">Edit</Link>
                <button type="button" className="btn btn-sm btn-outline" onClick={() => toggleActive(b.id)}>
                  {b.is_active ? "Deactivate" : "Activate"}
                </button>
                <button type="button" className="btn btn-sm btn-outline" onClick={() => setDeleteTarget(b)}>
                  Delete
                </button>
              </div>
            </div>
          ))}
        </div>
      )}

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title="Delete or Deactivate Bus?"
        message={`Remove ${deleteTarget?.bus_name} (${deleteTarget?.registration_number})? Buses with existing journeys will be deactivated to preserve trip history.`}
        confirmLabel="Confirm"
        danger
        onConfirm={confirmDelete}
        onCancel={() => setDeleteTarget(null)}
      />
    </div>
  );
}
