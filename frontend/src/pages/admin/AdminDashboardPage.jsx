import React, { useCallback, useEffect, useState } from "react";
import api, { extractErrorMessage } from "../../services/api";
import { ErrorAlert, LoadingSpinner, StatusBadge, SuccessAlert } from "../../components/CommonUI";

export default function AdminDashboardPage({ section = "overview" }) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [supportReplies, setSupportReplies] = useState({});
  const [newOp, setNewOp] = useState({
    full_name: "",
    company_name: "",
    email: "",
    phone_number: "",
    license_number: "",
    password: "",
    auto_verify: false,
  });

  const loadSection = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      let res;
      if (section === "overview") res = await api.get("/admin/overview/");
      else if (section === "customers") res = await api.get("/admin/customers/");
      else if (section === "operators") res = await api.get("/admin/operators/");
      else if (section === "fleet") res = await api.get("/admin/buses/");
      else if (section === "geography") res = await api.get("/admin/geography/");
      else if (section === "journeys") res = await api.get("/admin/journeys/");
      else if (section === "bookings") res = await api.get("/admin/bookings/");
      else if (section === "payments") res = await api.get("/admin/payments/");
      else if (section === "support") res = await api.get("/admin/support/");
      else if (section === "reports") res = await api.get("/admin/reports/");
      else if (section === "audit-logs") res = await api.get("/admin/audit-logs/");
      setData(res?.data?.results || res?.data);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [section]);

  useEffect(() => {
    loadSection();
  }, [loadSection]);

  const act = async (fn, msg) => {
    setError("");
    setSuccess("");
    try {
      await fn();
      setSuccess(msg);
      loadSection();
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  if (loading) return <LoadingSpinner label={`Loading admin ${section}...`} />;

  return (
    <div>
      <h1 style={{ marginTop: 0, textTransform: "capitalize" }}>Admin — {section.replace("-", " ")}</h1>
      <ErrorAlert message={error} onRetry={loadSection} />
      <SuccessAlert message={success} />

      {section === "overview" && data && (
        <div className="grid grid-3">
          <div className="card"><div>Customers</div><strong style={{ fontSize: "1.8rem" }}>{data.customers_count}</strong></div>
          <div className="card"><div>Operators (Pending: {data.pending_operators_count})</div><strong style={{ fontSize: "1.8rem" }}>{data.operators_count}</strong></div>
          <div className="card"><div>Fleet Buses (Pending: {data.pending_buses_count})</div><strong style={{ fontSize: "1.8rem" }}>{data.buses_count}</strong></div>
          <div className="card"><div>Pending Location Approvals</div><strong style={{ fontSize: "1.8rem" }}>{data.pending_location_approvals}</strong></div>
          <div className="card"><div>Active Journeys</div><strong style={{ fontSize: "1.8rem" }}>{data.active_journeys_count}</strong></div>
          <div className="card"><div>Production Bookings / Open Tickets</div><strong style={{ fontSize: "1.8rem" }}>{data.bookings_count} / {data.open_support_tickets}</strong></div>
        </div>
      )}

      {section === "customers" && Array.isArray(data) && (
        <div className="card table-wrap">
          <table className="data-table">
            <thead><tr><th>Name</th><th>Email</th><th>Phone</th><th>Lang</th><th>Active</th><th>Action</th></tr></thead>
            <tbody>
              {data.map((c) => (
                <tr key={c.id}>
                  <td>{c.full_name}</td><td>{c.email}</td><td>{c.phone_number}</td><td>{c.preferred_voice_language}</td>
                  <td><StatusBadge status={c.is_active ? "LIVE" : "PAUSED"} /></td>
                  <td>
                    <button type="button" className="btn btn-sm btn-outline" onClick={() => act(() => api.patch(`/admin/customers/${c.id}/`, { is_active: !c.is_active }), "Customer status updated.")}>
                      {c.is_active ? "Deactivate" : "Activate"}
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {section === "operators" && Array.isArray(data) && (
        <div className="grid" style={{ gap: "1.25rem" }}>
          <form
            className="card"
            onSubmit={(e) => {
              e.preventDefault();
              act(async () => {
                await api.post("/admin/operators/", newOp);
                setNewOp({ full_name: "", company_name: "", email: "", phone_number: "", license_number: "", password: "", auto_verify: false });
              }, "New operator account & profile created.");
            }}
          >
            <h3 style={{ marginTop: 0 }}>Create New Operator Account & Profile</h3>
            <div className="grid grid-3">
              <div className="form-group">
                <label className="form-label" htmlFor="op-name">Contact Full Name</label>
                <input id="op-name" className="form-control" required value={newOp.full_name} onChange={(e) => setNewOp({ ...newOp, full_name: e.target.value })} />
              </div>
              <div className="form-group">
                <label className="form-label" htmlFor="op-comp">Company Name</label>
                <input id="op-comp" className="form-control" required value={newOp.company_name} onChange={(e) => setNewOp({ ...newOp, company_name: e.target.value })} />
              </div>
              <div className="form-group">
                <label className="form-label" htmlFor="op-lic">License Number</label>
                <input id="op-lic" className="form-control" value={newOp.license_number} onChange={(e) => setNewOp({ ...newOp, license_number: e.target.value })} />
              </div>
              <div className="form-group">
                <label className="form-label" htmlFor="op-email">Email</label>
                <input id="op-email" type="email" className="form-control" required value={newOp.email} onChange={(e) => setNewOp({ ...newOp, email: e.target.value })} />
              </div>
              <div className="form-group">
                <label className="form-label" htmlFor="op-phone">Phone Number</label>
                <input id="op-phone" className="form-control" required value={newOp.phone_number} onChange={(e) => setNewOp({ ...newOp, phone_number: e.target.value })} />
              </div>
              <div className="form-group">
                <label className="form-label" htmlFor="op-pass">Temporary Password</label>
                <input id="op-pass" type="password" minLength={8} className="form-control" required value={newOp.password} onChange={(e) => setNewOp({ ...newOp, password: e.target.value })} />
              </div>
            </div>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "0.75rem" }}>
              <label style={{ display: "inline-flex", alignItems: "center", gap: "0.45rem" }}>
                <input type="checkbox" checked={newOp.auto_verify} onChange={(e) => setNewOp({ ...newOp, auto_verify: e.target.checked })} />
                Verify Operator Immediately
              </label>
              <button type="submit" className="btn btn-primary btn-sm">Create Operator</button>
            </div>
          </form>

          <div className="card table-wrap">
            <table className="data-table">
              <thead><tr><th>Company</th><th>Type</th><th>License</th><th>Status</th><th>Actions</th></tr></thead>
              <tbody>
                {data.map((op) => (
                  <tr key={op.id}>
                    <td><strong>{op.company_name}</strong></td>
                    <td>{op.operator_type}</td>
                    <td>{op.license_number || "--"}</td>
                    <td><StatusBadge status={op.verification_status} /></td>
                    <td style={{ display: "flex", gap: "0.4rem" }}>
                      <button type="button" className="btn btn-sm btn-primary" onClick={() => act(() => api.post(`/admin/operators/${op.id}/verify/`, { verification_status: "VERIFIED" }), "Operator verified.")}>Verify</button>
                      <button type="button" className="btn btn-sm btn-outline" onClick={() => act(() => api.post(`/admin/operators/${op.id}/verify/`, { verification_status: "REJECTED" }), "Operator rejected.")}>Reject</button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {section === "fleet" && Array.isArray(data) && (
        <div className="card table-wrap">
          <table className="data-table">
            <thead><tr><th>Bus</th><th>Reg No</th><th>Operator</th><th>Layout / Seats</th><th>Status</th><th>Actions</th></tr></thead>
            <tbody>
              {data.map((b) => (
                <tr key={b.id}>
                  <td><strong>{b.bus_name}</strong></td><td>{b.registration_number}</td><td>{b.operator_name}</td>
                  <td>{b.seat_layout_type} ({b.total_seats})</td>
                  <td><StatusBadge status={b.verification_status} /></td>
                  <td style={{ display: "flex", gap: "0.4rem" }}>
                    <button type="button" className="btn btn-sm btn-primary" onClick={() => act(() => api.post(`/admin/buses/${b.id}/verify/`, { verification_status: "VERIFIED" }), "Bus verified.")}>Verify</button>
                    <button type="button" className="btn btn-sm btn-outline" onClick={() => act(() => api.post(`/admin/buses/${b.id}/verify/`, { verification_status: "REJECTED" }), "Bus rejected.")}>Reject</button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {section === "geography" && data && (
        <div className="grid" style={{ gap: "1.25rem" }}>
          <div className="card table-wrap">
            <h3 style={{ marginTop: 0 }}>Custom Pickup & Coordinate Approvals ({(data.approvals || []).length})</h3>
            <table className="data-table">
              <thead><tr><th>Stop Name</th><th>Requested By</th><th>Coordinates</th><th>Status</th><th>Actions</th></tr></thead>
              <tbody>
                {(data.approvals || []).map((ap) => (
                  <tr key={ap.id}>
                    <td>{ap.proposed_name}</td><td>{ap.requested_by_email}</td><td>{ap.proposed_latitude}, {ap.proposed_longitude}</td>
                    <td><StatusBadge status={ap.status} /></td>
                    <td style={{ display: "flex", gap: "0.4rem" }}>
                      {ap.status === "PENDING" && (
                        <>
                          <button type="button" className="btn btn-sm btn-primary" onClick={() => act(() => api.post(`/admin/geography/approvals/${ap.id}/review/`, { decision: "APPROVED" }), "Location approved.")}>Approve</button>
                          <button type="button" className="btn btn-sm btn-outline" onClick={() => act(() => api.post(`/admin/geography/approvals/${ap.id}/review/`, { decision: "REJECTED" }), "Location rejected.")}>Reject</button>
                        </>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="card table-wrap">
            <h3 style={{ marginTop: 0 }}>Approved Routes ({(data.routes || []).length})</h3>
            <table className="data-table">
              <thead><tr><th>Code</th><th>Route Name</th><th>Distance</th><th>Stops</th><th>Status</th></tr></thead>
              <tbody>
                {(data.routes || []).map((r) => (
                  <tr key={r.id}>
                    <td><code>{r.code}</code></td><td>{r.name}</td><td>{r.total_distance_km} km</td>
                    <td>{(r.stops || []).length}</td><td><StatusBadge status={r.approval_status} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="card table-wrap">
            <h3 style={{ marginTop: 0 }}>Verified Bus Stops ({(data.stops || []).length})</h3>
            <table className="data-table">
              <thead><tr><th>Code</th><th>Name</th><th>City</th><th>Coordinates</th><th>Status</th></tr></thead>
              <tbody>
                {(data.stops || []).map((st) => (
                  <tr key={st.id}>
                    <td><code>{st.code}</code></td><td>{st.name}</td><td>{st.city_name || st.district_name}</td><td>{st.latitude}, {st.longitude}</td><td><StatusBadge status={st.approval_status} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {section === "journeys" && Array.isArray(data) && (
        <div className="card table-wrap">
          <table className="data-table">
            <thead><tr><th>Service</th><th>Bus</th><th>Route</th><th>Provider</th><th>Eligibility</th><th>Demo Eligible</th><th>Actions</th></tr></thead>
            <tbody>
              {data.map((j) => (
                <tr key={j.id}>
                  <td><strong>{j.service_number}</strong></td><td>{j.bus_name}</td><td>{j.source_stop_name} &rarr; {j.destination_stop_name}</td>
                  <td>{j.source_provider}</td><td><StatusBadge status={j.eligibility_status} /></td>
                  <td><StatusBadge status={j.is_demo_eligible ? "ELIGIBLE" : "INELIGIBLE"} /></td>
                  <td style={{ display: "flex", gap: "0.4rem", flexWrap: "wrap" }}>
                    <button type="button" className="btn btn-sm btn-primary" onClick={() => act(() => api.post(`/admin/journeys/${j.id}/eligibility/`, { eligibility_status: "ELIGIBLE" }), "Journey marked eligible.")}>Eligible</button>
                    <button type="button" className="btn btn-sm btn-outline" onClick={() => act(() => api.post(`/admin/journeys/${j.id}/eligibility/`, { eligibility_status: "INELIGIBLE" }), "Journey marked ineligible.")}>Ineligible</button>
                    <button type="button" className="btn btn-sm btn-secondary" onClick={() => act(() => api.post(`/admin/journeys/${j.id}/eligibility/`, { eligibility_status: j.eligibility_status, is_demo_eligible: !j.is_demo_eligible }), "Demo eligibility updated.")}>
                      {j.is_demo_eligible ? "Disable Demo" : "Allow Demo"}
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {section === "bookings" && Array.isArray(data) && (
        <div className="card table-wrap">
          <table className="data-table">
            <thead><tr><th>Ref</th><th>Customer</th><th>Bus</th><th>Segment</th><th>Total</th><th>Status</th></tr></thead>
            <tbody>
              {data.map((b) => (
                <tr key={b.id}>
                  <td><strong>{b.booking_reference}</strong></td><td>{b.customer_name}</td><td>{b.bus_name}</td>
                  <td>{b.boarding_stop_name} &rarr; {b.destination_stop_name}</td><td>₹{b.total_amount}</td><td><StatusBadge status={b.status} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {section === "payments" && Array.isArray(data) && (
        <div className="card table-wrap">
          <table className="data-table">
            <thead><tr><th>Txn Ref</th><th>Booking</th><th>Method</th><th>Amount</th><th>Status</th><th>Simulated Note</th></tr></thead>
            <tbody>
              {data.map((p) => (
                <tr key={p.id}>
                  <td><code>{p.transaction_reference}</code></td><td>{p.booking_reference}</td><td>{p.payment_method}</td><td>₹{p.amount}</td><td><StatusBadge status={p.status} /></td><td>{p.note}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {section === "support" && Array.isArray(data) && (
        <div className="grid" style={{ gap: "1rem" }}>
          {data.map((t) => (
            <div key={t.id} className="card">
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                <strong>{t.ticket_number} — {t.subject} ({t.user_email})</strong>
                <StatusBadge status={t.status} />
              </div>
              <div style={{ margin: "0.6rem 0", display: "flex", flexDirection: "column", gap: "0.35rem" }}>
                {(t.messages || []).map((m) => (
                  <div key={m.id} style={{ padding: "0.45rem 0.65rem", background: "var(--bg-subtle)", borderRadius: "8px", fontSize: "0.86rem" }}>
                    <strong>{m.sender_name}:</strong> {m.message}
                  </div>
                ))}
              </div>
              <div style={{ display: "flex", gap: "0.5rem", flexWrap: "wrap" }}>
                <input
                  className="form-control"
                  style={{ flex: 1 }}
                  placeholder="Staff reply..."
                  value={supportReplies[t.id] || ""}
                  onChange={(e) => setSupportReplies((p) => ({ ...p, [t.id]: e.target.value }))}
                />
                <button type="button" className="btn btn-sm btn-primary" onClick={() => act(() => api.post(`/admin/support/${t.id}/update/`, { status: "IN_PROGRESS", reply: supportReplies[t.id] || "" }), "Support reply sent.")}>
                  Reply & Mark In Progress
                </button>
                <button type="button" className="btn btn-sm btn-dark" onClick={() => act(() => api.post(`/admin/support/${t.id}/update/`, { status: "RESOLVED", reply: supportReplies[t.id] || "" }), "Ticket resolved.")}>
                  Resolve
                </button>
              </div>
            </div>
          ))}
        </div>
      )}

      {section === "reports" && data && (
        <div className="card">
          <h3 style={{ marginTop: 0 }}>Platform Reports</h3>
          <p><strong>Simulated Payment Volume:</strong> ₹{data.simulated_payment_volume} ({data.note})</p>
          <h4>Bookings by Status</h4>
          <pre style={{ background: "var(--bg-subtle)", padding: "0.75rem", borderRadius: "8px" }}>{JSON.stringify(data.bookings_by_status, null, 2)}</pre>
          <h4>Journeys by Provider</h4>
          <pre style={{ background: "var(--bg-subtle)", padding: "0.75rem", borderRadius: "8px" }}>{JSON.stringify(data.journeys_by_provider, null, 2)}</pre>
        </div>
      )}

      {section === "audit-logs" && Array.isArray(data) && (
        <div className="card table-wrap">
          <table className="data-table">
            <thead><tr><th>Time</th><th>Actor</th><th>Action</th><th>Target</th><th>Details</th></tr></thead>
            <tbody>
              {data.map((a) => (
                <tr key={a.id}>
                  <td>{new Date(a.created_at).toLocaleString()}</td>
                  <td>{a.actor_email || "System"}</td>
                  <td><code>{a.action}</code></td>
                  <td>{a.target_type}:{a.target_id}</td>
                  <td><code>{JSON.stringify(a.details)}</code></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
