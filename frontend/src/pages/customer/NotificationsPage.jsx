import React, { useCallback, useEffect, useState } from "react";
import api, { extractErrorMessage } from "../../services/api";
import { EmptyState, ErrorAlert, LoadingSpinner, StatusBadge } from "../../components/CommonUI";

export default function NotificationsPage() {
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    try {
      const res = await api.get("/notifications/");
      setItems(res.data?.results || res.data || []);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const markAllRead = async () => {
    await api.post("/notifications/read-all/");
    load();
  };

  if (loading) return <LoadingSpinner label="Loading notifications..." />;

  return (
    <div>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "1rem" }}>
        <h1 style={{ margin: 0 }}>Notifications</h1>
        {items.some((n) => !n.is_read) && (
          <button type="button" className="btn btn-sm btn-secondary" onClick={markAllRead}>
            Mark All as Read
          </button>
        )}
      </div>
      <ErrorAlert message={error} onRetry={load} />
      {items.length === 0 ? (
        <EmptyState title="No notifications" description="Booking confirmations and journey protection alerts appear here." />
      ) : (
        <div className="grid" style={{ gap: "0.75rem" }}>
          {items.map((n) => (
            <div key={n.id} className="card" style={{ opacity: n.is_read ? 0.78 : 1, borderLeft: n.is_read ? undefined : "4px solid var(--brand-primary)" }}>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "0.3rem" }}>
                <strong>{n.title}</strong>
                <div style={{ display: "flex", gap: "0.4rem" }}>
                  <StatusBadge status={n.category} />
                  {n.is_demo && <span className="badge badge-info">DEMO</span>}
                </div>
              </div>
              <p style={{ margin: "0 0 0.35rem", color: "var(--text-secondary)" }}>{n.body}</p>
              <div style={{ fontSize: "0.78rem", color: "var(--text-muted)" }}>{new Date(n.created_at).toLocaleString()}</div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
