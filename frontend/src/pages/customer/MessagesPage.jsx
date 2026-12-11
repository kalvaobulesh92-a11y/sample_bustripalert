import React, { useCallback, useEffect, useState } from "react";
import { MessageSquare, Phone, Volume2 } from "lucide-react";
import api, { extractErrorMessage } from "../../services/api";
import { ErrorAlert, InfoBanner, LoadingSpinner, StatusBadge } from "../../components/CommonUI";
import IncomingCallModal from "../../components/IncomingCallModal";

const LANG_CODE_MAP = { en: "en-IN", te: "te-IN", hi: "hi-IN", ur: "ur-PK" };

export default function MessagesPage() {
  const [data, setData] = useState({ calls: [], sms: [], simulation_notice: "" });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [activeCall, setActiveCall] = useState(null);

  const load = useCallback(async () => {
    try {
      const res = await api.get("/messages/");
      setData(res.data);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const replayVoice = (text, language) => {
    if (!("speechSynthesis" in window)) return;
    window.speechSynthesis.cancel();
    const utter = new SpeechSynthesisUtterance(text);
    utter.lang = LANG_CODE_MAP[language] || "en-IN";
    window.speechSynthesis.speak(utter);
  };

  if (loading) return <LoadingSpinner label="Loading simulated call & SMS centre..." />;

  return (
    <div>
      <h1 style={{ marginTop: 0 }}>Simulated Calls & SMS Centre</h1>
      <InfoBanner message={data.simulation_notice || "All calls and SMS messages are simulated inside BusTripAlert (₹0 telecom cost)."} />
      <ErrorAlert message={error} onRetry={load} />

      <div className="grid grid-2">
        <div className="card">
          <h3 style={{ marginTop: 0, display: "flex", alignItems: "center", gap: "0.45rem" }}>
            <Phone size={18} /> Simulated Incoming Calls ({data.calls.length})
          </h3>
          {data.calls.length === 0 ? (
            <p style={{ color: "var(--text-muted)" }}>No simulated calls yet.</p>
          ) : (
            <div className="grid" style={{ gap: "0.75rem" }}>
              {data.calls.map((c) => (
                <div key={c.id} style={{ padding: "0.8rem", border: "1px solid var(--border-color)", borderRadius: "10px" }}>
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "0.35rem" }}>
                    <span className="badge badge-danger">SIMULATED CALL &bull; {c.stage_code}</span>
                    <StatusBadge status={c.status} />
                  </div>
                  <p style={{ margin: "0.35rem 0", fontSize: "0.9rem" }}>{c.script_text}</p>
                  <div style={{ fontSize: "0.78rem", color: "var(--text-muted)", marginBottom: "0.5rem" }}>
                    Language: {c.language.toUpperCase()} &middot; {new Date(c.created_at).toLocaleString()}
                    {c.passenger_action ? ` · Response: ${c.passenger_action}` : ""}
                  </div>
                  <div style={{ display: "flex", gap: "0.5rem" }}>
                    <button type="button" className="btn btn-sm btn-secondary" onClick={() => replayVoice(c.script_text, c.language)}>
                      <Volume2 size={14} /> Playback
                    </button>
                    <button type="button" className="btn btn-sm btn-primary" onClick={() => setActiveCall(c)}>
                      Open Call Screen
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="card">
          <h3 style={{ marginTop: 0, display: "flex", alignItems: "center", gap: "0.45rem" }}>
            <MessageSquare size={18} /> Simulated SMS Inbox ({data.sms.length})
          </h3>
          {data.sms.length === 0 ? (
            <p style={{ color: "var(--text-muted)" }}>No simulated SMS messages yet.</p>
          ) : (
            <div className="grid" style={{ gap: "0.75rem" }}>
              {data.sms.map((m) => (
                <div key={m.id} style={{ padding: "0.8rem", border: "1px solid var(--border-color)", borderRadius: "10px" }}>
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "0.35rem" }}>
                    <span className="badge badge-info">SIMULATED SMS &bull; {m.stage_code}</span>
                    <StatusBadge status={m.delivery_status} />
                  </div>
                  <p style={{ margin: "0.35rem 0", fontSize: "0.9rem" }}>{m.message_content}</p>
                  <div style={{ fontSize: "0.78rem", color: "var(--text-muted)" }}>
                    Trigger: {m.trigger_reason} &middot; Lang: {m.language.toUpperCase()} &middot; {new Date(m.created_at).toLocaleString()}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {activeCall && (
        <IncomingCallModal
          call={activeCall}
          onClose={() => setActiveCall(null)}
          onUpdated={load}
        />
      )}
    </div>
  );
}
