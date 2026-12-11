import React, { useEffect, useState } from "react";
import api, { extractErrorMessage } from "../../services/api";
import { useAuth } from "../../context/AuthContext";
import { ErrorAlert, LoadingSpinner, SuccessAlert } from "../../components/CommonUI";

export default function ProfilePage() {
  const { setUser } = useAuth();
  const [form, setForm] = useState(null);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  useEffect(() => {
    api
      .get("/auth/profile/")
      .then((res) => setForm(res.data))
      .catch((err) => setError(extractErrorMessage(err)));
  }, []);

  const handleSave = async (e) => {
    e.preventDefault();
    setSaving(true);
    setError("");
    setSuccess("");
    try {
      const res = await api.patch("/auth/profile/", {
        full_name: form.full_name,
        phone_number: form.phone_number,
        preferred_voice_language: form.preferred_voice_language,
        emergency_contact_name: form.emergency_contact_name || "",
        emergency_contact_phone: form.emergency_contact_phone || "",
        sms_alerts_enabled: form.sms_alerts_enabled,
        call_alerts_enabled: form.call_alerts_enabled,
      });
      setForm(res.data);
      setUser(res.data);
      setSuccess("Profile and voice alert preferences updated.");
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  if (!form) return <LoadingSpinner label="Loading profile..." />;

  return (
    <div style={{ maxWidth: "660px" }}>
      <h1 style={{ marginTop: 0 }}>Passenger Profile & Alert Preferences</h1>
      <ErrorAlert message={error} />
      <SuccessAlert message={success} />

      <form onSubmit={handleSave} className="card">
        <div className="form-group">
          <label className="form-label">Email</label>
          <input className="form-control" disabled value={form.email} />
        </div>
        <div className="form-group">
          <label className="form-label" htmlFor="prof-name">Full Name</label>
          <input id="prof-name" className="form-control" required value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} />
        </div>
        <div className="form-group">
          <label className="form-label" htmlFor="prof-phone">Phone Number</label>
          <input id="prof-phone" className="form-control" required value={form.phone_number} onChange={(e) => setForm({ ...form, phone_number: e.target.value })} />
        </div>
        <div className="form-group">
          <label className="form-label" htmlFor="prof-lang">Preferred Voice Language</label>
          <select id="prof-lang" className="form-control" value={form.preferred_voice_language} onChange={(e) => setForm({ ...form, preferred_voice_language: e.target.value })}>
            <option value="en">English</option>
            <option value="te">Telugu</option>
            <option value="hi">Hindi</option>
            <option value="ur">Urdu</option>
          </select>
        </div>
        <div className="grid grid-2">
          <div className="form-group">
            <label className="form-label" htmlFor="prof-ec-name">Emergency Contact Name</label>
            <input id="prof-ec-name" className="form-control" value={form.emergency_contact_name || ""} onChange={(e) => setForm({ ...form, emergency_contact_name: e.target.value })} />
          </div>
          <div className="form-group">
            <label className="form-label" htmlFor="prof-ec-phone">Emergency Contact Phone</label>
            <input id="prof-ec-phone" className="form-control" value={form.emergency_contact_phone || ""} onChange={(e) => setForm({ ...form, emergency_contact_phone: e.target.value })} />
          </div>
        </div>
        <div style={{ display: "flex", gap: "1.5rem", marginBottom: "1rem" }}>
          <label style={{ display: "flex", alignItems: "center", gap: "0.4rem" }}>
            <input type="checkbox" checked={Boolean(form.call_alerts_enabled)} onChange={(e) => setForm({ ...form, call_alerts_enabled: e.target.checked })} />
            Simulated Call Alerts
          </label>
          <label style={{ display: "flex", alignItems: "center", gap: "0.4rem" }}>
            <input type="checkbox" checked={Boolean(form.sms_alerts_enabled)} onChange={(e) => setForm({ ...form, sms_alerts_enabled: e.target.checked })} />
            Simulated SMS Alerts
          </label>
        </div>
        <button type="submit" className="btn btn-primary" disabled={saving}>
          {saving ? "Saving..." : "Save Profile"}
        </button>
      </form>
    </div>
  );
}
