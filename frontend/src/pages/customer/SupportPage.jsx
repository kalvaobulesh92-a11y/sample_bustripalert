import React, { useCallback, useEffect, useState } from "react";
import api, { extractErrorMessage } from "../../services/api";
import { ErrorAlert, LoadingSpinner, StatusBadge, SuccessAlert } from "../../components/CommonUI";

export default function SupportPage() {
  const [tickets, setTickets] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [form, setForm] = useState({ category: "GENERAL", subject: "", message: "" });
  const [replyText, setReplyText] = useState({});

  const load = useCallback(async () => {
    try {
      const res = await api.get("/support/");
      setTickets(res.data || []);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const handleCreate = async (e) => {
    e.preventDefault();
    setError("");
    setSuccess("");
    try {
      const res = await api.post("/support/", form);
      setSuccess(`Support ticket ${res.data.ticket_number} created.`);
      setForm({ category: "GENERAL", subject: "", message: "" });
      load();
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  const handleSendReply = async (ticketId) => {
    const text = (replyText[ticketId] || "").trim();
    if (!text) return;
    try {
      await api.post(`/support/${ticketId}/messages/`, { message: text });
      setReplyText((p) => ({ ...p, [ticketId]: "" }));
      load();
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  if (loading) return <LoadingSpinner label="Loading support tickets..." />;

  return (
    <div>
      <h1 style={{ marginTop: 0 }}>Customer Support</h1>
      <ErrorAlert message={error} onRetry={load} />
      <SuccessAlert message={success} />

      <div className="grid grid-2" style={{ alignItems: "start" }}>
        <form onSubmit={handleCreate} className="card">
          <h3 style={{ marginTop: 0 }}>Create Support Request</h3>
          <div className="form-group">
            <label className="form-label" htmlFor="sup-cat">Category</label>
            <select id="sup-cat" className="form-control" value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })}>
              <option value="GENERAL">General Support</option>
              <option value="BOARDING_HELP">Boarding Help</option>
              <option value="MISSED_BUS">Missed Bus Assistance</option>
              <option value="BOOKING_ISSUE">Booking Issue</option>
              <option value="TRACKING_ISSUE">Tracking Issue</option>
            </select>
          </div>
          <div className="form-group">
            <label className="form-label" htmlFor="sup-subj">Subject</label>
            <input id="sup-subj" className="form-control" required value={form.subject} onChange={(e) => setForm({ ...form, subject: e.target.value })} />
          </div>
          <div className="form-group">
            <label className="form-label" htmlFor="sup-msg">Message</label>
            <textarea id="sup-msg" rows={4} className="form-control" required value={form.message} onChange={(e) => setForm({ ...form, message: e.target.value })} />
          </div>
          <button type="submit" className="btn btn-primary">Submit Support Ticket</button>
        </form>

        <div className="grid" style={{ gap: "1rem" }}>
          {tickets.length === 0 ? (
            <div className="card">No support tickets yet.</div>
          ) : (
            tickets.map((t) => (
              <div key={t.id} className="card">
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                  <strong>{t.ticket_number} — {t.subject}</strong>
                  <StatusBadge status={t.status} />
                </div>
                <div style={{ fontSize: "0.8rem", color: "var(--text-muted)", marginBottom: "0.65rem" }}>
                  Category: {t.category} &middot; Priority: {t.priority}
                </div>
                <div style={{ display: "flex", flexDirection: "column", gap: "0.4rem", marginBottom: "0.75rem" }}>
                  {(t.messages || []).map((m) => (
                    <div key={m.id} style={{ padding: "0.5rem 0.7rem", borderRadius: "8px", background: m.is_staff_reply ? "var(--bg-accent-soft)" : "var(--bg-subtle)" }}>
                      <div style={{ fontSize: "0.75rem", fontWeight: 700 }}>
                        {m.sender_name} ({m.is_staff_reply ? "Support Staff" : "You"})
                      </div>
                      <div style={{ fontSize: "0.88rem" }}>{m.message}</div>
                    </div>
                  ))}
                </div>
                <div style={{ display: "flex", gap: "0.5rem" }}>
                  <input
                    className="form-control"
                    placeholder="Add reply..."
                    value={replyText[t.id] || ""}
                    onChange={(e) => setReplyText((p) => ({ ...p, [t.id]: e.target.value }))}
                  />
                  <button type="button" className="btn btn-sm btn-dark" onClick={() => handleSendReply(t.id)}>
                    Send
                  </button>
                </div>
              </div>
            ))
          )}
        </div>
      </div>
    </div>
  );
}
