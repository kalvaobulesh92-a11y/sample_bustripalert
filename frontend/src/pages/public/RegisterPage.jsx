import React, { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "../../context/AuthContext";
import { extractErrorMessage } from "../../services/api";
import { ErrorAlert } from "../../components/CommonUI";

export default function RegisterPage() {
  const { register } = useAuth();
  const navigate = useNavigate();
  const [form, setForm] = useState({
    full_name: "",
    phone_number: "",
    email: "",
    password: "",
    confirm_password: "",
    preferred_voice_language: "en",
  });
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    if (form.password !== form.confirm_password) {
      setError("Password and confirm password do not match.");
      return;
    }
    setSubmitting(true);
    try {
      await register(form);
      navigate("/customer", { replace: true });
    } catch (err) {
      setError(extractErrorMessage(err, "Registration failed. Please check your details."));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="container" style={{ paddingTop: "2.5rem", maxWidth: "500px" }}>
      <div className="card">
        <h1 style={{ marginTop: 0, fontSize: "1.6rem" }}>Create Passenger Account</h1>
        <p style={{ color: "var(--text-muted)", marginTop: "-0.3rem", marginBottom: "1.2rem" }}>
          Public registration creates a protected Customer account.
        </p>
        <ErrorAlert message={error} />
        <form onSubmit={handleSubmit}>
          <div className="form-group">
            <label className="form-label" htmlFor="reg-name">Full Name</label>
            <input id="reg-name" className="form-control" required value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} />
          </div>
          <div className="form-group">
            <label className="form-label" htmlFor="reg-phone">Phone Number</label>
            <input id="reg-phone" className="form-control" required placeholder="+919876543210" value={form.phone_number} onChange={(e) => setForm({ ...form, phone_number: e.target.value })} />
          </div>
          <div className="form-group">
            <label className="form-label" htmlFor="reg-email">Email</label>
            <input id="reg-email" type="email" className="form-control" required value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
          </div>
          <div className="form-group">
            <label className="form-label" htmlFor="reg-lang">Preferred Voice Language</label>
            <select id="reg-lang" className="form-control" value={form.preferred_voice_language} onChange={(e) => setForm({ ...form, preferred_voice_language: e.target.value })}>
              <option value="en">English</option>
              <option value="te">Telugu</option>
              <option value="hi">Hindi</option>
              <option value="ur">Urdu</option>
            </select>
          </div>
          <div className="grid grid-2">
            <div className="form-group">
              <label className="form-label" htmlFor="reg-pass">Password</label>
              <input id="reg-pass" type="password" className="form-control" required minLength={8} value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} />
            </div>
            <div className="form-group">
              <label className="form-label" htmlFor="reg-cpass">Confirm Password</label>
              <input id="reg-cpass" type="password" className="form-control" required minLength={8} value={form.confirm_password} onChange={(e) => setForm({ ...form, confirm_password: e.target.value })} />
            </div>
          </div>
          <button type="submit" className="btn btn-primary" style={{ width: "100%" }} disabled={submitting}>
            {submitting ? "Creating Account..." : "Register as Customer"}
          </button>
        </form>
        <p style={{ marginTop: "1rem", marginBottom: 0, textAlign: "center", fontSize: "0.9rem" }}>
          Already have an account? <Link to="/login" style={{ color: "var(--brand-primary)", fontWeight: 700 }}>Login</Link>
        </p>
      </div>
    </div>
  );
}
