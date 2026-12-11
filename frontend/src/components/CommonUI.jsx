import React from "react";
import { AlertCircle, CheckCircle2, Info, Loader2 } from "lucide-react";

export function LoadingSpinner({ label = "Loading..." }) {
  return (
    <div style={{ display: "flex", alignItems: "center", justifyContent: "center", gap: "0.6rem", padding: "2rem" }} role="status">
      <Loader2 size={20} className="spin" style={{ color: "var(--brand-primary)" }} />
      <span style={{ color: "var(--text-secondary)", fontWeight: 500 }}>{label}</span>
    </div>
  );
}

export function ErrorAlert({ message, onRetry }) {
  if (!message) return null;
  return (
    <div className="alert-banner error" role="alert" style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "1rem", marginBottom: "1rem" }}>
      <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
        <AlertCircle size={18} />
        <span>{message}</span>
      </div>
      {onRetry && (
        <button type="button" className="btn btn-sm btn-outline" onClick={onRetry}>
          Retry
        </button>
      )}
    </div>
  );
}

export function SuccessAlert({ message }) {
  if (!message) return null;
  return (
    <div className="alert-banner success" role="status" style={{ display: "flex", alignItems: "center", gap: "0.5rem", marginBottom: "1rem" }}>
      <CheckCircle2 size={18} />
      <span>{message}</span>
    </div>
  );
}

export function InfoBanner({ message }) {
  if (!message) return null;
  return (
    <div className="alert-banner info" style={{ display: "flex", alignItems: "center", gap: "0.5rem", marginBottom: "1rem" }}>
      <Info size={18} />
      <span>{message}</span>
    </div>
  );
}

export function EmptyState({ title, description, action }) {
  return (
    <div className="card" style={{ textAlign: "center", padding: "2.25rem 1.25rem" }}>
      <h3 style={{ margin: "0 0 0.4rem" }}>{title}</h3>
      <p style={{ margin: "0 0 1rem", color: "var(--text-muted)" }}>{description}</p>
      {action}
    </div>
  );
}

export function StatusBadge({ status }) {
  const s = String(status || "").toUpperCase();
  let cls = "badge-neutral";
  if (["VERIFIED", "APPROVED", "CONFIRMED", "BOARDED", "COMPLETED", "LIVE", "ELIGIBLE", "SIMULATED_SUCCESS", "RESOLVED"].includes(s)) {
    cls = "badge-success";
  } else if (["PENDING", "PENDING_PAYMENT", "BOARDING_SOON", "GRACE_ACTIVE", "STALE", "PAUSED", "IN_PROGRESS", "RINGING", "APPROACHING_3KM", "APPROACHING_2KM"].includes(s)) {
    cls = "badge-warning";
  } else if (["REJECTED", "CANCELLED", "SUSPENDED", "UNAVAILABLE", "MISSED", "MISSED_ASSISTANCE", "SIMULATED_FAILED", "ASSISTANCE_REQUESTED"].includes(s)) {
    cls = "badge-danger";
  } else if (["IN_TRANSIT", "BOARDING", "SCHEDULED", "RUNNING", "OPEN", "AT_BOARDING_STOP", "AT_DESTINATION"].includes(s)) {
    cls = "badge-info";
  }
  return <span className={`badge ${cls}`}>{s.replaceAll("_", " ")}</span>;
}

export function ConfirmDialog({ open, title, message, confirmLabel = "Confirm", onConfirm, onCancel, danger = false }) {
  if (!open) return null;
  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="confirm-dialog-title"
      style={{
        position: "fixed",
        inset: 0,
        background: "rgba(0,0,0,0.55)",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        zIndex: 100,
        padding: "1rem",
      }}
    >
      <div className="card" style={{ maxWidth: "420px", width: "100%" }}>
        <h3 id="confirm-dialog-title" style={{ marginTop: 0 }}>{title}</h3>
        <p style={{ color: "var(--text-secondary)" }}>{message}</p>
        <div style={{ display: "flex", justifyContent: "flex-end", gap: "0.6rem", marginTop: "1.2rem" }}>
          <button type="button" className="btn btn-secondary" onClick={onCancel}>
            Cancel
          </button>
          <button
            type="button"
            className={`btn ${danger ? "btn-primary" : "btn-dark"}`}
            onClick={onConfirm}
          >
            {confirmLabel}
          </button>
        </div>
      </div>
    </div>
  );
}
