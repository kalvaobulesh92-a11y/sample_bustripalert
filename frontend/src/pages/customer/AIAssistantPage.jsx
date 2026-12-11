import React, { useEffect, useState } from "react";
import { Mic, Send } from "lucide-react";
import api, { extractErrorMessage } from "../../services/api";
import { ErrorAlert } from "../../components/CommonUI";

export default function AIAssistantPage() {
  const [sessions, setSessions] = useState([]);
  const [selectedSessionId, setSelectedSessionId] = useState("");
  const [inputText, setInputText] = useState("");
  const [messages, setMessages] = useState([
    {
      role: "assistant",
      text: "Hello! I am your BusTripAlert Travel Assistant. Tell me if you are in the bus, coming to the stop, missed the bus, or want to pause/cancel reminders or reach human support.",
    },
  ]);
  const [error, setError] = useState("");
  const [listening, setListening] = useState(false);

  useEffect(() => {
    api
      .get("/protection/sessions/")
      .then((res) => {
        const list = res.data || [];
        setSessions(list);
        if (list.length > 0) setSelectedSessionId(String(list[0].id));
      })
      .catch(() => {});
  }, []);

  const sendMessage = async (e) => {
    e?.preventDefault?.();
    if (!inputText.trim()) return;
    const text = inputText.trim();
    setInputText("");
    setError("");
    setMessages((prev) => [...prev, { role: "user", text }]);

    try {
      const res = await api.post("/protection/responses/", {
        protection_session_id: selectedSessionId ? Number(selectedSessionId) : undefined,
        raw_text: text,
      });
      const reply =
        res.data?.response?.system_note ||
        res.data?.assistant_reply ||
        "Protection status updated.";
      setMessages((prev) => [...prev, { role: "assistant", text: reply }]);
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  const handleVoice = () => {
    const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SpeechRec) return;
    const rec = new SpeechRec();
    rec.lang = "en-IN";
    setListening(true);
    rec.onresult = (ev) => {
      setInputText(ev.results?.[0]?.[0]?.transcript || "");
      setListening(false);
    };
    rec.onerror = () => setListening(false);
    rec.onend = () => setListening(false);
    rec.start();
  };

  const hasSpeechRec = typeof window !== "undefined" && Boolean(window.SpeechRecognition || window.webkitSpeechRecognition);

  return (
    <div style={{ maxWidth: "760px" }}>
      <h1 style={{ marginTop: 0 }}>AI Travel Protection Assistant</h1>
      <ErrorAlert message={error} />

      {sessions.length > 0 && (
        <div className="form-group">
          <label className="form-label" htmlFor="ai-session">Active Protection Session</label>
          <select id="ai-session" className="form-control" value={selectedSessionId} onChange={(e) => setSelectedSessionId(e.target.value)}>
            {sessions.map((s) => (
              <option key={s.id} value={s.id}>
                {s.booking_reference} — {s.bus_name} ({s.boarding_status})
              </option>
            ))}
          </select>
        </div>
      )}

      <div className="card" style={{ minHeight: "300px", display: "flex", flexDirection: "column", gap: "0.75rem", marginBottom: "1rem" }}>
        {messages.map((m, idx) => (
          <div
            key={idx}
            style={{
              alignSelf: m.role === "user" ? "flex-end" : "flex-start",
              background: m.role === "user" ? "var(--brand-primary)" : "var(--bg-subtle)",
              color: m.role === "user" ? "#ffffff" : "var(--text-primary)",
              padding: "0.7rem 0.95rem",
              borderRadius: "12px",
              maxWidth: "82%",
            }}
          >
            {m.text}
          </div>
        ))}
      </div>

      <form onSubmit={sendMessage} style={{ display: "flex", gap: "0.5rem" }}>
        <input
          className="form-control"
          placeholder="Type e.g. 'I am in the bus', 'I am coming', 'I missed the bus', 'pause alerts'..."
          value={inputText}
          onChange={(e) => setInputText(e.target.value)}
        />
        {hasSpeechRec && (
          <button type="button" className="btn btn-secondary" onClick={handleVoice}>
            <Mic size={16} /> {listening ? "..." : "Voice"}
          </button>
        )}
        <button type="submit" className="btn btn-primary">
          <Send size={16} /> Send
        </button>
      </form>
    </div>
  );
}
