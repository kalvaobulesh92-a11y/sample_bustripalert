import React, { useCallback, useEffect, useState } from "react";
import api, { extractErrorMessage } from "../../services/api";
import { EmptyState, ErrorAlert, LoadingSpinner, StatusBadge, SuccessAlert } from "../../components/CommonUI";

export default function JourneyProtectionPage() {
  const [sessions, setSessions] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [feedback, setFeedback] = useState("");

  const loadSessions = useCallback(async () => {
    try {
      const res = await api.get("/protection/sessions/");
      setSessions(res.data || []);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadSessions();
  }, [loadSessions]);

  const triggerAction = async (sessionId, action) => {
    setError("");
    setFeedback("");
    try {
      const res = await api.post("/protection/responses/", {
        protection_session_id: sessionId,
        action,
      });
      setFeedback(res.data?.response?.system_note || `Action ${action} saved.`);
      loadSessions();
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  if (loading) return <LoadingSpinner label="Loading protection sessions..." />;

  return (
    <div>
      <h1 style={{ marginTop: 0 }}>Journey Protection Engine</h1>
      <p style={{ color: "var(--text-muted)", marginTop: "-0.3rem" }}>
        Boarding protection (-4 to +4 stops, max 9 simulated calls & 9 SMS) + Destination protection (3 km, 2 km, and arrival).
      </p>

      <ErrorAlert message={error} onRetry={loadSessions} />
      <SuccessAlert message={feedback} />

      {sessions.length === 0 ? (
        <EmptyState
          title="No protection sessions"
          description="Book a journey with Journey Protection enabled to see boarding & destination alerts here."
        />
      ) : (
        <div className="grid" style={{ gap: "1.25rem" }}>
          {sessions.map((ps) => (
            <div key={ps.id} className="card">
              <div style={{ display: "flex", flexWrap: "wrap", justifyContent: "space-between", gap: "1rem", marginBottom: "1rem" }}>
                <div>
                  <h3 style={{ margin: 0 }}>{ps.booking_reference} — {ps.bus_name}</h3>
                  <div style={{ color: "var(--text-secondary)", fontSize: "0.9rem" }}>
                    Boarding: <strong>{ps.boarding_stop_name}</strong> (#{ps.boarding_stop_order}) &rarr; Destination: <strong>{ps.destination_stop_name}</strong> (#{ps.destination_stop_order})
                  </div>
                </div>
                <div style={{ display: "flex", gap: "0.5rem", alignItems: "center", flexWrap: "wrap" }}>
                  <StatusBadge status={ps.boarding_status} />
                  <StatusBadge status={ps.destination_status} />
                </div>
              </div>

              <div className="grid grid-4" style={{ marginBottom: "1rem" }}>
                <div style={{ padding: "0.7rem", background: "var(--bg-subtle)", borderRadius: "8px" }}>
                  <div style={{ fontSize: "0.76rem", color: "var(--text-muted)" }}>Boarding Calls</div>
                  <strong>{ps.boarding_calls_sent} / 9</strong>
                </div>
                <div style={{ padding: "0.7rem", background: "var(--bg-subtle)", borderRadius: "8px" }}>
                  <div style={{ fontSize: "0.76rem", color: "var(--text-muted)" }}>Boarding SMS</div>
                  <strong>{ps.boarding_sms_sent} / 9</strong>
                </div>
                <div style={{ padding: "0.7rem", background: "var(--bg-subtle)", borderRadius: "8px" }}>
                  <div style={{ fontSize: "0.76rem", color: "var(--text-muted)" }}>Destination Calls</div>
                  <strong>{ps.destination_calls_sent} / 3</strong>
                </div>
                <div style={{ padding: "0.7rem", background: "var(--bg-subtle)", borderRadius: "8px" }}>
                  <div style={{ fontSize: "0.76rem", color: "var(--text-muted)" }}>Destination SMS</div>
                  <strong>{ps.destination_sms_sent} / 3</strong>
                </div>
              </div>

              <div style={{ display: "flex", flexWrap: "wrap", gap: "0.5rem", marginBottom: "1rem" }}>
                <button type="button" className="btn btn-sm btn-primary" onClick={() => triggerAction(ps.id, "I_AM_IN_THE_BUS")}>
                  I AM IN THE BUS
                </button>
                <button type="button" className="btn btn-sm btn-secondary" onClick={() => triggerAction(ps.id, "I_AM_COMING")}>
                  I AM COMING
                </button>
                <button type="button" className="btn btn-sm btn-outline" onClick={() => triggerAction(ps.id, "I_MISSED_THE_BUS")}>
                  I MISSED THE BUS
                </button>
                <button type="button" className="btn btn-sm btn-outline" onClick={() => triggerAction(ps.id, "CANCEL_REMINDERS")}>
                  CANCEL REMINDERS
                </button>
                <button type="button" className="btn btn-sm btn-outline" onClick={() => triggerAction(ps.id, ps.is_paused ? "RESUME_ALERTS" : "PAUSE_ALERTS")}>
                  {ps.is_paused ? "RESUME ALERTS" : "PAUSE ALERTS"}
                </button>
                <button type="button" className="btn btn-sm btn-dark" onClick={() => triggerAction(ps.id, "HUMAN_SUPPORT")}>
                  HUMAN SUPPORT
                </button>
                <button type="button" className="btn btn-sm btn-secondary" onClick={() => triggerAction(ps.id, "CONFIRM_DESTINATION_ALIGHT")}>
                  CONFIRM ALIGHTED
                </button>
              </div>

              {(ps.alert_logs || []).length > 0 && (
                <div>
                  <strong style={{ fontSize: "0.85rem" }}>Dispatched Idempotent Stages:</strong>
                  <div style={{ display: "flex", flexWrap: "wrap", gap: "0.4rem", marginTop: "0.4rem" }}>
                    {ps.alert_logs.map((log) => (
                      <span key={log.id} className="badge badge-neutral">
                        {log.alert_category}: {log.stage_code}
                      </span>
                    ))}
                  </div>
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
