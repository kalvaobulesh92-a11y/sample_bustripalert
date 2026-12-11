import React, { useEffect, useState } from "react";
import api, { extractErrorMessage } from "../../services/api";
import { EmptyState, ErrorAlert, LoadingSpinner, StatusBadge } from "../../components/CommonUI";

export default function OperatorBookingsPage() {
  const [bookings, setBookings] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    api
      .get("/operator/bookings/")
      .then((res) => setBookings(res.data || []))
      .catch((err) => setError(extractErrorMessage(err)))
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <LoadingSpinner label="Loading operator bookings..." />;

  return (
    <div>
      <h1 style={{ marginTop: 0 }}>Bookings on My Fleet</h1>
      <ErrorAlert message={error} />
      {bookings.length === 0 ? (
        <EmptyState title="No passenger bookings yet" description="Bookings made on your active journeys appear here." />
      ) : (
        <div className="card table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>Ref</th>
                <th>Passenger</th>
                <th>Bus</th>
                <th>Segment</th>
                <th>Seats</th>
                <th>Amount</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              {bookings.map((b) => (
                <tr key={b.id}>
                  <td><strong>{b.booking_reference}</strong></td>
                  <td>{b.customer_name}</td>
                  <td>{b.bus_name}</td>
                  <td>{b.boarding_stop_name} &rarr; {b.destination_stop_name}</td>
                  <td>{(b.booked_seats || []).map((s) => s.seat_number).join(", ")}</td>
                  <td>₹{b.total_amount}</td>
                  <td><StatusBadge status={b.status} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
