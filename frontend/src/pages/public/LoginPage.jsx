import React, { useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "../../context/AuthContext";
import { extractErrorMessage } from "../../services/api";
import { ErrorAlert } from "../../components/CommonUI";
import { getDashboardHomePath } from "../../layouts/PublicLayout";

export default function LoginPage() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      const loggedUser = await login(email, password);
      const from = location.state?.from;
      if (from?.pathname && loggedUser.role === "CUSTOMER") {
        navigate(`${from.pathname}${from.search || ""}`, { replace: true });
      } else {
        navigate(getDashboardHomePath(loggedUser.role), { replace: true });
      }
    } catch (err) {
      setError(extractErrorMessage(err, "Invalid email or password."));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="container" style={{ paddingTop: "3rem", maxWidth: "460px" }}>
      <div className="card">
        <h1 style={{ marginTop: 0, fontSize: "1.6rem" }}>Sign In to BusTripAlert</h1>
        <p style={{ color: "var(--text-muted)", marginTop: "-0.3rem", marginBottom: "1.2rem" }}>
          Access your bookings, live bus tracking, and journey protection alerts.
        </p>
        <ErrorAlert message={error} />
        <form onSubmit={handleSubmit}>
          <div className="form-group">
            <label className="form-label" htmlFor="login-email">Email Address</label>
            <input
              id="login-email"
              type="email"
              className="form-control"
              required
              autoComplete="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
            />
          </div>
          <div className="form-group">
            <label className="form-label" htmlFor="login-password">Password</label>
            <input
              id="login-password"
              type="password"
              className="form-control"
              required
              autoComplete="current-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
          </div>
          <button type="submit" className="btn btn-primary" style={{ width: "100%" }} disabled={submitting}>
            {submitting ? "Signing in..." : "Login"}
          </button>
        </form>
        <p style={{ marginTop: "1rem", marginBottom: 0, textAlign: "center", fontSize: "0.9rem" }}>
          New passenger? <Link to="/register" style={{ color: "var(--brand-primary)", fontWeight: 700 }}>Register here</Link>
        </p>
      </div>
    </div>
  );
}
