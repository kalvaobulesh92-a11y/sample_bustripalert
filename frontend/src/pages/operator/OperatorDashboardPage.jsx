import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import api, { extractErrorMessage } from "../../services/api";
import { ErrorAlert, InfoBanner, LoadingSpinner, StatusBadge } from "../../components/CommonUI";

export default function OperatorDashboardPage() {
  const [profile, setProfile] = useState(null);
  const [buses, setBuses] = useState([]);
  const [journeys, setJourneys] = useState([]);
  const [bookings, setBookings] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    // Fetch profile first so new/legacy operator records exist cleanly before concurrent fleet/journey fetches
    api
      .get("/operator/profile/")
      .then((p) => {
        if (!active) return;
        setProfile(p.data);
        return Promise.all([
          api.get("/operator/buses/"),
          api.get("/operator/journeys/"),
          api.get("/operator/bookings/"),
        ]).then(([b, j, bk]) => {
          if (!active) return;
          setBuses(b.data?.results || b.data || []);
          setJourneys(j.data || []);
          setBookings(bk.data || []);
        });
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

  if (loading) return <LoadingSpinner label="Loading operator dashboard..." />;

  const isVerified = profile?.verification_status === "VERIFIED";

  return (
    <div>
      <div style={{ display: "flex", flexWrap: "wrap", justifyContent: "space-between", alignItems: "center", gap: "1rem", marginBottom: "1.25rem" }}>
        <div>
          <h1 style={{ margin: 0 }}>{profile?.company_name || "Operator Dashboard"}</h1>
          <div style={{ marginTop: "0.3rem" }}>
            Verification Status: <StatusBadge status={profile?.verification_status} />
          </div>
        </div>
        <div style={{ display: "flex", gap: "0.6rem" }}>
          <Link to="/operator/fleet/add" className="btn btn-secondary">Add Bus</Link>
          {isVerified && <Link to="/operator/journeys/create" className="btn btn-primary">Create Journey</Link>}
        </div>
      </div>

      {profile && profile.verification_status === "PENDING" && (
        <InfoBanner message="Your operator account is pending Admin verification. You can review your profile and prepare fleet records, while public journey scheduling unlocks once Admin approves your operator verification." />
      )}
      {profile && (profile.verification_status === "REJECTED" || profile.verification_status === "SUSPENDED") && (
        <ErrorAlert message={`Operator account status is ${profile.verification_status}.${profile.rejection_reason ? ` Reason: ${profile.rejection_reason}` : ""} Please contact platform administration.`} />
      )}

      <ErrorAlert message={error} />

      <div className="grid grid-4" style={{ marginBottom: "1.5rem" }}>
        <div className="card">
          <div style={{ color: "var(--text-muted)", fontSize: "0.85rem" }}>Fleet Buses</div>
          <div style={{ fontSize: "1.8rem", fontWeight: 800 }}>{buses.length}</div>
        </div>
        <div className="card">
          <div style={{ color: "var(--text-muted)", fontSize: "0.85rem" }}>Active Buses</div>
          <div style={{ fontSize: "1.8rem", fontWeight: 800 }}>{buses.filter((b) => b.is_active).length}</div>
        </div>
        <div className="card">
          <div style={{ color: "var(--text-muted)", fontSize: "0.85rem" }}>Scheduled / Active Journeys</div>
          <div style={{ fontSize: "1.8rem", fontWeight: 800 }}>{journeys.length}</div>
        </div>
        <div className="card">
          <div style={{ color: "var(--text-muted)", fontSize: "0.85rem" }}>Passenger Bookings</div>
          <div style={{ fontSize: "1.8rem", fontWeight: 800 }}>{bookings.length}</div>
        </div>
      </div>

      <div className="card">
        <h3 style={{ marginTop: 0 }}>Recent Journeys</h3>
        {journeys.length === 0 ? (
          <p style={{ color: "var(--text-muted)" }}>No journeys yet. Create one from an approved route.</p>
        ) : (
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Service</th>
                  <th>Bus</th>
                  <th>Route</th>
                  <th>Date</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                {journeys.slice(0, 6).map((j) => (
                  <tr key={j.id}>
                    <td><Link to={`/operator/journeys/${j.id}`} style={{ fontWeight: 700, color: "var(--brand-primary)" }}>{j.service_number}</Link></td>
                    <td>{j.bus_name} ({j.registration_number})</td>
                    <td>{j.source_stop_name} &rarr; {j.destination_stop_name}</td>
                    <td>{j.journey_date}</td>
                    <td><StatusBadge status={j.status} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
