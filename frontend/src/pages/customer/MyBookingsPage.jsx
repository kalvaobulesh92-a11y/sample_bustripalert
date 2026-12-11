import React, { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import api, { extractErrorMessage } from "../../services/api";
import { ConfirmDialog, EmptyState, ErrorAlert, LoadingSpinner, StatusBadge, SuccessAlert } from "../../components/CommonUI";

export default function MyBookingsPage() {
  const [bookings, setBookings] = useState([]);
  const [payments, setPayments] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [successMsg, setSuccessMsg] = useState("");
  const [cancelTarget, setCancelTarget] = useState(null);
  const [expandedId, setExpandedId] = useState(null);

  const fetchData = useCallback(async () => {
    setError("");
    try {
      const [bRes, pRes] = await Promise.all([api.get("/bookings/"), api.get("/bookings/payments/")]);
      setBookings(bRes.data || []);
      setPayments(pRes.data?.results || pRes.data || []);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchData();
  }, [fetchData]);

  const confirmCancel = async () => {
    if (!cancelTarget) return;
    try {
      await api.post(`/bookings/${cancelTarget.id}/cancel/`, { reason: "Cancelled by passenger via My Bookings" });
      setSuccessMsg(`Booking ${cancelTarget.booking_reference} cancelled with simulated refund.`);
      setCancelTarget(null);
      fetchData();
    } catch (err) {
      setError(extractErrorMessage(err));
      setCancelTarget(null);
    }
  };

  if (loading) return <LoadingSpinner label="Loading bookings..." />;

  return (
    <div>
      <h1 style={{ marginTop: 0 }}>My Bookings & Simulated Payment History</h1>
      <ErrorAlert message={error} onRetry={fetchData} />
      <SuccessAlert message={successMsg} />

      {bookings.length === 0 ? (
        <EmptyState
          title="No bookings yet"
          description="Search verified buses to book a seat with boarding and destination protection."
          action={<Link to="/customer/search" className="btn btn-primary">Search Buses</Link>}
        />
      ) : (
        <div className="grid" style={{ gap: "1rem", marginBottom: "2rem" }}>
          {bookings.map((b) => (
            <div key={b.id} className="card">
              <div style={{ display: "flex", flexWrap: "wrap", justifyContent: "space-between", gap: "1rem" }}>
                <div>
                  <div style={{ display: "flex", alignItems: "center", gap: "0.5rem", flexWrap: "wrap" }}>
                    <strong style={{ fontSize: "1.08rem" }}>{b.booking_reference}</strong>
                    <StatusBadge status={b.status} />
                    {b.is_demo && <span className="badge badge-info">DEMO ISOLATED</span>}
                  </div>
                  <div style={{ marginTop: "0.35rem", color: "var(--text-secondary)" }}>
                    <strong>{b.bus_name}</strong> ({b.registration_number}) &middot; {b.operator_name}
                  </div>
                  <div style={{ fontSize: "0.9rem", marginTop: "0.25rem" }}>
                    {b.boarding_stop_name} &rarr; {b.destination_stop_name}
                  </div>
                  <div style={{ fontSize: "0.85rem", color: "var(--text-muted)", marginTop: "0.25rem" }}>
                    Seats: {(b.booked_seats || []).map((s) => `${s.seat_number} (${s.passenger_name})`).join(", ")}
                  </div>
                </div>

                <div style={{ textAlign: "right" }}>
                  <div style={{ fontSize: "1.2rem", fontWeight: 800 }}>₹{b.total_amount}</div>
                  <div style={{ display: "flex", gap: "0.5rem", marginTop: "0.6rem", justifyContent: "flex-end", flexWrap: "wrap" }}>
                    <button
                      type="button"
                      className="btn btn-sm btn-outline"
                      onClick={() => setExpandedId((cur) => (cur === b.id ? null : b.id))}
                    >
                      {expandedId === b.id ? "Hide Details" : "Booking Details"}
                    </button>
                    <Link to={`/customer/tracking?journey_id=${b.journey_id}`} className="btn btn-sm btn-secondary">
                      Track Bus
                    </Link>
                    {["CONFIRMED", "BOARDED"].includes(b.status) && (
                      <button type="button" className="btn btn-sm btn-outline" onClick={() => setCancelTarget(b)}>
                        Cancel Booking
                      </button>
                    )}
                  </div>
                </div>
              </div>

              {expandedId === b.id && (
                <div style={{ marginTop: "0.9rem", paddingTop: "0.9rem", borderTop: "1px solid var(--border-color)", fontSize: "0.86rem" }}>
                  <div className="grid grid-2">
                    <div>
                      <strong>Journey Schedule</strong>
                      <div>Departure: {new Date(b.departure_datetime).toLocaleString()}</div>
                      <div>Boarding Stop: #{b.boarding_stop_order} {b.boarding_stop_name}</div>
                      <div>Destination Stop: #{b.destination_stop_order} {b.destination_stop_name}</div>
                      <div>Protection Enabled: {b.protection_enabled ? "Yes" : "No"}</div>
                    </div>
                    <div>
                      <strong>Status History</strong>
                      {(b.status_history || []).map((h, idx) => (
                        <div key={idx} style={{ color: "var(--text-secondary)" }}>
                          {h.new_status} — {h.reason} ({new Date(h.created_at).toLocaleString()})
                        </div>
                      ))}
                    </div>
                  </div>
                </div>
              )}
            </div>
          ))}
        </div>
      )}

      {payments.length > 0 && (
        <div className="card">
          <h3 style={{ marginTop: 0 }}>Simulated Payment History</h3>
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Reference</th>
                  <th>Booking</th>
                  <th>Method</th>
                  <th>Amount</th>
                  <th>Status</th>
                  <th>Note</th>
                </tr>
              </thead>
              <tbody>
                {payments.map((p) => (
                  <tr key={p.id}>
                    <td><code>{p.transaction_reference}</code></td>
                    <td>{p.booking_reference}</td>
                    <td>{p.payment_method}</td>
                    <td>₹{p.amount}</td>
                    <td><StatusBadge status={p.status} /></td>
                    <td style={{ fontSize: "0.82rem", color: "var(--text-muted)" }}>{p.note}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      <ConfirmDialog
        open={Boolean(cancelTarget)}
        title="Cancel Booking?"
        message={`Cancel ${cancelTarget?.booking_reference}? Seat reservations will be released and a simulated refund recorded.`}
        confirmLabel="Confirm Cancellation"
        danger
        onConfirm={confirmCancel}
        onCancel={() => setCancelTarget(null)}
      />
    </div>
  );
}
