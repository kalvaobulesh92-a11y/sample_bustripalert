import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Bell, Compass, Search, ShieldCheck, Ticket } from "lucide-react";
import api, { extractErrorMessage } from "../../services/api";
import { ErrorAlert, LoadingSpinner, StatusBadge } from "../../components/CommonUI";
import { useAuth } from "../../context/AuthContext";

export default function CustomerDashboardPage() {
  const { user } = useAuth();
  const [bookings, setBookings] = useState([]);
  const [sessions, setSessions] = useState([]);
  const [notifications, setNotifications] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    Promise.all([
      api.get("/bookings/"),
      api.get("/protection/sessions/"),
      api.get("/notifications/"),
    ])
      .then(([bRes, pRes, nRes]) => {
        if (!active) return;
        setBookings(bRes.data || []);
        setSessions(pRes.data || []);
        setNotifications(nRes.data?.results || nRes.data || []);
      })
      .catch((err) => {
        if (active) setError(extractErrorMessage(err));
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  if (loading) return <LoadingSpinner label="Loading passenger dashboard..." />;

  const activeBookings = bookings.filter((b) => ["CONFIRMED", "BOARDED", "ASSISTANCE_REQUESTED"].includes(b.status));
  const activeProtection = sessions.filter((s) => s.destination_status !== "COMPLETED");
  const unreadCount = notifications.filter((n) => !n.is_read).length;

  return (
    <div>
      <div style={{ display: "flex", flexWrap: "wrap", justifyContent: "space-between", alignItems: "center", gap: "1rem", marginBottom: "1.25rem" }}>
        <div>
          <h1 style={{ margin: 0 }}>Welcome back, {user?.full_name}</h1>
          <p style={{ margin: "0.25rem 0 0", color: "var(--text-muted)" }}>
            Voice alert language: <strong>{user?.preferred_voice_language?.toUpperCase()}</strong>
          </p>
        </div>
        <Link to="/customer/search" className="btn btn-primary">
          <Search size={16} /> Search & Book Bus
        </Link>
      </div>

      <ErrorAlert message={error} />

      <div className="grid grid-4" style={{ marginBottom: "1.5rem" }}>
        <div className="card">
          <div style={{ color: "var(--text-muted)", fontSize: "0.85rem" }}>Active Journeys</div>
          <div style={{ fontSize: "1.8rem", fontWeight: 800, marginTop: "0.25rem" }}>{activeBookings.length}</div>
        </div>
        <div className="card">
          <div style={{ color: "var(--text-muted)", fontSize: "0.85rem" }}>Protected Sessions</div>
          <div style={{ fontSize: "1.8rem", fontWeight: 800, marginTop: "0.25rem" }}>{activeProtection.length}</div>
        </div>
        <div className="card">
          <div style={{ color: "var(--text-muted)", fontSize: "0.85rem" }}>Total Bookings</div>
          <div style={{ fontSize: "1.8rem", fontWeight: 800, marginTop: "0.25rem" }}>{bookings.length}</div>
        </div>
        <div className="card">
          <div style={{ color: "var(--text-muted)", fontSize: "0.85rem" }}>Unread Alerts</div>
          <div style={{ fontSize: "1.8rem", fontWeight: 800, marginTop: "0.25rem" }}>{unreadCount}</div>
        </div>
      </div>

      <div className="grid grid-2">
        <div className="card">
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "0.75rem" }}>
            <h3 style={{ margin: 0, display: "flex", alignItems: "center", gap: "0.45rem" }}>
              <Compass size={18} /> Active Protected Journeys
            </h3>
            <Link to="/customer/active-journey" className="btn btn-sm btn-outline">Open Active View</Link>
          </div>
          {activeBookings.length === 0 ? (
            <p style={{ color: "var(--text-muted)" }}>No active journeys right now. Search verified buses to book and enable protection.</p>
          ) : (
            <div className="grid" style={{ gap: "0.75rem" }}>
              {activeBookings.slice(0, 3).map((b) => (
                <div key={b.id} style={{ padding: "0.8rem", border: "1px solid var(--border-color)", borderRadius: "10px" }}>
                  <div style={{ display: "flex", justifyContent: "space-between", marginBottom: "0.3rem" }}>
                    <strong>{b.bus_name} ({b.booking_reference})</strong>
                    <StatusBadge status={b.status} />
                  </div>
                  <div style={{ fontSize: "0.88rem", color: "var(--text-secondary)" }}>
                    {b.boarding_stop_name} &rarr; {b.destination_stop_name}
                  </div>
                  <div style={{ display: "flex", gap: "0.5rem", marginTop: "0.6rem" }}>
                    <Link to={`/customer/tracking?journey_id=${b.journey_id}`} className="btn btn-sm btn-secondary">Live Map</Link>
                    <Link to="/customer/protection" className="btn btn-sm btn-primary">Protection Controls</Link>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="card">
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "0.75rem" }}>
            <h3 style={{ margin: 0, display: "flex", alignItems: "center", gap: "0.45rem" }}>
              <Bell size={18} /> Latest Notifications
            </h3>
            <Link to="/customer/notifications" className="btn btn-sm btn-outline">View All</Link>
          </div>
          {notifications.length === 0 ? (
            <p style={{ color: "var(--text-muted)" }}>No notifications yet.</p>
          ) : (
            <div className="grid" style={{ gap: "0.6rem" }}>
              {notifications.slice(0, 4).map((n) => (
                <div key={n.id} style={{ padding: "0.65rem", borderRadius: "8px", background: "var(--bg-subtle)" }}>
                  <div style={{ fontWeight: 700, fontSize: "0.88rem" }}>{n.title}</div>
                  <div style={{ fontSize: "0.82rem", color: "var(--text-secondary)" }}>{n.body}</div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      <div className="card" style={{ marginTop: "1rem", display: "flex", flexWrap: "wrap", gap: "0.75rem" }}>
        <Link to="/customer/bookings" className="btn btn-outline"><Ticket size={16} /> My Bookings</Link>
        <Link to="/customer/protection" className="btn btn-outline"><ShieldCheck size={16} /> Boarding & Destination Protection</Link>
        <Link to="/customer/messages" className="btn btn-outline">Simulated Call & SMS Centre</Link>
      </div>
    </div>
  );
}
