import React, { useEffect, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { ShieldCheck } from "lucide-react";
import api, { extractErrorMessage } from "../../services/api";
import { ErrorAlert, InfoBanner } from "../../components/CommonUI";
import { useAuth } from "../../context/AuthContext";

export default function BookingCheckoutPage() {
  const { state } = useLocation();
  const { user } = useAuth();
  const navigate = useNavigate();

  const [passengers, setPassengers] = useState(() =>
    (state?.selectedSeats || []).map((s, idx) => ({
      seat_id: s.id,
      seat_number: s.seat_number,
      passenger_name: idx === 0 ? user?.full_name || "" : "",
      passenger_age: 26,
      passenger_gender: "Unspecified",
    }))
  );
  const [paymentMethod, setPaymentMethod] = useState("SIMULATED_UPI");
  const [protectionEnabled, setProtectionEnabled] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [secondsLeft, setSecondsLeft] = useState(() =>
    state?.expiresAt ? Math.max(0, Math.floor((new Date(state.expiresAt).getTime() - Date.now()) / 1000)) : null
  );

  useEffect(() => {
    if (!state?.expiresAt) return;
    const timer = setInterval(() => {
      const diff = Math.max(0, Math.floor((new Date(state.expiresAt).getTime() - Date.now()) / 1000));
      setSecondsLeft(diff);
    }, 1000);
    return () => clearInterval(timer);
  }, [state?.expiresAt]);

  if (!state?.journey || !state?.selectedSeats?.length) {
    return (
      <div className="card">
        <h3>No seat selection found</h3>
        <Link to="/customer/search" className="btn btn-primary">Search Buses</Link>
      </div>
    );
  }

  const holdExpired = secondsLeft !== null && secondsLeft <= 0;
  const totalAmount = (Number(state.segmentFare) * passengers.length).toFixed(2);

  const handleConfirmBooking = async (simulateFailure = false) => {
    setError("");
    setSubmitting(true);
    try {
      await api.post("/bookings/", {
        journey_id: state.journey.id,
        boarding_stop_id: state.boardingStopId,
        destination_stop_id: state.destinationStopId,
        passengers: passengers.map((p) => ({
          seat_id: p.seat_id,
          passenger_name: p.passenger_name,
          passenger_age: Number(p.passenger_age) || null,
          passenger_gender: p.passenger_gender,
        })),
        payment_method: paymentMethod,
        hold_token: state.holdToken,
        protection_enabled: protectionEnabled,
        simulate_failure: simulateFailure,
      });
      navigate("/customer/bookings", { replace: true });
    } catch (err) {
      setError(extractErrorMessage(err, "Simulated payment or booking failed."));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div style={{ maxWidth: "780px" }}>
      <h1 style={{ marginTop: 0 }}>Confirm Booking & Simulated Payment</h1>
      <InfoBanner message="SIMULATED PAYMENT NOTICE: This checkout is 100% simulated for BusTripAlert demonstration and testing. No real money is charged." />
      <ErrorAlert message={error} />

      <div className="card" style={{ marginBottom: "1rem" }}>
        <h3 style={{ marginTop: 0 }}>{state.journey.bus_name} ({state.journey.registration_number})</h3>
        <p style={{ margin: 0, color: holdExpired ? "var(--status-danger)" : "var(--text-secondary)", fontWeight: holdExpired ? 700 : 400 }}>
          {holdExpired
            ? "Seat hold expired. Please return to Seat Selection to re-lock seats."
            : secondsLeft !== null
              ? `Seat hold active — expires in ${Math.floor(secondsLeft / 60)}m ${secondsLeft % 60}s`
              : "Seat hold active"}
        </p>
      </div>

      <div className="card" style={{ marginBottom: "1rem" }}>
        <h3 style={{ marginTop: 0 }}>Passenger Details</h3>
        {passengers.map((p, idx) => (
          <div key={p.seat_id} className="grid grid-3" style={{ marginBottom: "0.75rem", paddingBottom: "0.75rem", borderBottom: "1px solid var(--border-color)" }}>
            <div className="form-group" style={{ marginBottom: 0 }}>
              <label className="form-label">Seat {p.seat_number} — Full Name</label>
              <input
                className="form-control"
                required
                value={p.passenger_name}
                onChange={(e) => {
                  const next = [...passengers];
                  next[idx].passenger_name = e.target.value;
                  setPassengers(next);
                }}
              />
            </div>
            <div className="form-group" style={{ marginBottom: 0 }}>
              <label className="form-label">Age</label>
              <input
                type="number"
                className="form-control"
                value={p.passenger_age}
                onChange={(e) => {
                  const next = [...passengers];
                  next[idx].passenger_age = e.target.value;
                  setPassengers(next);
                }}
              />
            </div>
            <div className="form-group" style={{ marginBottom: 0 }}>
              <label className="form-label">Gender</label>
              <select
                className="form-control"
                value={p.passenger_gender}
                onChange={(e) => {
                  const next = [...passengers];
                  next[idx].passenger_gender = e.target.value;
                  setPassengers(next);
                }}
              >
                <option value="Unspecified">Unspecified</option>
                <option value="Female">Female</option>
                <option value="Male">Male</option>
                <option value="Other">Other</option>
              </select>
            </div>
          </div>
        ))}
      </div>

      <div className="card">
        <h3 style={{ marginTop: 0 }}>Simulated Payment Method</h3>
        <div className="form-group">
          <select className="form-control" value={paymentMethod} onChange={(e) => setPaymentMethod(e.target.value)}>
            <option value="SIMULATED_UPI">Simulated UPI (₹0 Test Mode)</option>
            <option value="SIMULATED_CARD">Simulated Debit/Credit Card</option>
            <option value="SIMULATED_NETBANKING">Simulated NetBanking</option>
          </select>
        </div>

        <label style={{ display: "flex", alignItems: "center", gap: "0.5rem", marginBottom: "1rem", fontWeight: 600 }}>
          <input type="checkbox" checked={protectionEnabled} onChange={(e) => setProtectionEnabled(e.target.checked)} />
          <ShieldCheck size={17} style={{ color: "var(--brand-primary)" }} />
          Enable BusTripAlert Boarding & Destination Protection
        </label>

        <div style={{ display: "flex", flexWrap: "wrap", justifyContent: "space-between", alignItems: "center", gap: "1rem" }}>
          <div style={{ fontSize: "1.3rem", fontWeight: 800 }}>Simulated Total: ₹{totalAmount}</div>
          <div style={{ display: "flex", gap: "0.6rem" }}>
            <button type="button" className="btn btn-outline" disabled={submitting || holdExpired} onClick={() => handleConfirmBooking(true)}>
              Simulate Payment Failure
            </button>
            <button type="button" className="btn btn-primary" disabled={submitting || holdExpired} onClick={() => handleConfirmBooking(false)}>
              {submitting ? "Processing..." : "Confirm Simulated Payment"}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
