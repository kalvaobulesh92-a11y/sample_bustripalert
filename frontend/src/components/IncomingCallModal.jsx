import React, { useState } from "react";
import { Mic, Phone, PhoneOff, Volume2 } from "lucide-react";
import api from "../services/api";

const LANG_CODE_MAP = {
  en: "en-IN",
  te: "te-IN",
  hi: "hi-IN",
  ur: "ur-PK",
};

export default function IncomingCallModal({ call, onClose, onUpdated }) {
  const [answered, setAnswered] = useState(call?.status === "ANSWERED");
  const [textInput, setTextInput] = useState("");
  const [listening, setListening] = useState(false);
  const [busy, setBusy] = useState(false);

  if (!call) return null;

  const speakScript = () => {
    if (!("speechSynthesis" in window)) return;
    window.speechSynthesis.cancel();
    const utter = new SpeechSynthesisUtterance(call.script_text);
    utter.lang = LANG_CODE_MAP[call.language] || "en-IN";
    window.speechSynthesis.speak(utter);
  };

  const handleAnswer = async () => {
    setBusy(true);
    try {
      await api.post(`/messages/calls/${call.id}/action/`, { event: "ANSWER" });
      setAnswered(true);
      speakScript();
      onUpdated?.();
    } finally {
      setBusy(false);
    }
  };

  const handleMiss = async () => {
    setBusy(true);
    try {
      window.speechSynthesis?.cancel();
      await api.post(`/messages/calls/${call.id}/action/`, { event: "MISS" });
      onUpdated?.();
      onClose();
    } finally {
      setBusy(false);
    }
  };

  const handleCompleteAction = async (passengerAction, channel = "VOICE_SIM", rawText = "") => {
    setBusy(true);
    try {
      window.speechSynthesis?.cancel();
      await api.post(`/messages/calls/${call.id}/action/`, {
        event: "COMPLETE",
        passenger_action: passengerAction,
        channel,
        raw_text: rawText,
      });
      onUpdated?.();
      onClose();
    } finally {
      setBusy(false);
    }
  };

  const startVoiceRecognition = () => {
    const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SpeechRec) return;
    const rec = new SpeechRec();
    rec.lang = LANG_CODE_MAP[call.language] || "en-IN";
    rec.interimResults = false;
    setListening(true);
    rec.onresult = (e) => {
      const transcript = e.results?.[0]?.[0]?.transcript || "";
      setTextInput(transcript);
      setListening(false);
    };
    rec.onerror = () => setListening(false);
    rec.onend = () => setListening(false);
    rec.start();
  };

  const submitTextFallback = async (e) => {
    e.preventDefault();
    if (!textInput.trim()) return;
    setBusy(true);
    try {
      await api.post("/protection/responses/", {
        protection_session_id: call.protection_session,
        raw_text: textInput.trim(),
      });
      await api.post(`/messages/calls/${call.id}/action/`, { event: "COMPLETE", raw_text: textInput.trim() });
      onUpdated?.();
      onClose();
    } finally {
      setBusy(false);
    }
  };

  const hasSpeechRec = typeof window !== "undefined" && Boolean(window.SpeechRecognition || window.webkitSpeechRecognition);

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label="Simulated Incoming AI Protection Call"
      style={{
        position: "fixed",
        inset: 0,
        background: "rgba(0,0,0,0.72)",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        zIndex: 120,
        padding: "1rem",
      }}
    >
      <div className="card" style={{ maxWidth: "460px", width: "100%", borderTop: "5px solid var(--brand-primary)" }}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "0.75rem" }}>
          <span className="badge badge-danger">SIMULATED AI CALL ({call.language.toUpperCase()})</span>
          <span className="badge badge-neutral">{call.stage_code}</span>
        </div>

        <h3 style={{ margin: "0 0 0.35rem" }}>BusTripAlert Journey Protection</h3>
        <p style={{ margin: "0 0 0.75rem", fontSize: "0.82rem", color: "var(--text-muted)" }}>
          Browser-simulated incoming voice call (₹0 cost — no real telecom call placed).
        </p>

        <div style={{ background: "var(--bg-subtle)", padding: "0.9rem", borderRadius: "10px", marginBottom: "1rem" }}>
          <p style={{ margin: 0, fontWeight: 500 }}>{call.script_text}</p>
        </div>

        {!answered ? (
          <div style={{ display: "flex", gap: "0.75rem", justifyContent: "center" }}>
            <button type="button" className="btn btn-primary" disabled={busy} onClick={handleAnswer}>
              <Phone size={16} /> Answer Call
            </button>
            <button type="button" className="btn btn-dark" disabled={busy} onClick={handleMiss}>
              <PhoneOff size={16} /> Decline / Miss
            </button>
          </div>
        ) : (
          <div>
            <div style={{ display: "flex", gap: "0.5rem", flexWrap: "wrap", marginBottom: "0.9rem" }}>
              <button type="button" className="btn btn-sm btn-secondary" onClick={speakScript}>
                <Volume2 size={15} /> Replay Voice
              </button>
              {hasSpeechRec && (
                <button type="button" className="btn btn-sm btn-secondary" onClick={startVoiceRecognition}>
                  <Mic size={15} /> {listening ? "Listening..." : "Speak Response"}
                </button>
              )}
            </div>

            <div style={{ fontSize: "0.82rem", fontWeight: 700, marginBottom: "0.45rem", color: "var(--text-secondary)" }}>
              Quick Click Response:
            </div>
            <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "0.5rem", marginBottom: "0.9rem" }}>
              <button type="button" className="btn btn-sm btn-primary" disabled={busy} onClick={() => handleCompleteAction("I_AM_IN_THE_BUS")}>
                I AM IN THE BUS
              </button>
              <button type="button" className="btn btn-sm btn-secondary" disabled={busy} onClick={() => handleCompleteAction("I_AM_COMING")}>
                I AM COMING
              </button>
              <button type="button" className="btn btn-sm btn-outline" disabled={busy} onClick={() => handleCompleteAction("I_MISSED_THE_BUS")}>
                I MISSED THE BUS
              </button>
              <button type="button" className="btn btn-sm btn-outline" disabled={busy} onClick={() => handleCompleteAction("PAUSE_ALERTS")}>
                PAUSE ALERTS
              </button>
              <button type="button" className="btn btn-sm btn-outline" disabled={busy} onClick={() => handleCompleteAction("CANCEL_REMINDERS")}>
                CANCEL REMINDERS
              </button>
              <button type="button" className="btn btn-sm btn-dark" disabled={busy} onClick={() => handleCompleteAction("HUMAN_SUPPORT")}>
                HUMAN SUPPORT
              </button>
            </div>

            <form onSubmit={submitTextFallback} style={{ display: "flex", gap: "0.5rem" }}>
              <input
                className="form-control"
                placeholder="Or type response (e.g. I am in the bus)..."
                value={textInput}
                onChange={(e) => setTextInput(e.target.value)}
              />
              <button type="button" className="btn btn-dark" onClick={submitTextFallback} disabled={busy}>
                Send
              </button>
            </form>
            <div style={{ textAlign: "right", marginTop: "0.6rem" }}>
              <button type="button" className="btn btn-sm btn-outline" onClick={onClose}>
                Close
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
