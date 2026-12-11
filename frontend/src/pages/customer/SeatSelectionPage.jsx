import React, { useCallback, useEffect, useState } from "react";
import { useNavigate, useParams, useSearchParams } from "react-router-dom";
import api, { extractErrorMessage } from "../../services/api";
import { ErrorAlert, LoadingSpinner } from "../../components/CommonUI";

export default function SeatSelectionPage() {
  const { id } = useParams();
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();

  const [journey, setJourney] = useState(null);
  const [boardingStopId, setBoardingStopId] = useState(searchParams.get("source_stop_id") || "");
  const [destStopId, setDestStopId] = useState(searchParams.get("destination_stop_id") || "");
  const [seatData, setSeatData] = useState(null);
  const [selectedSeats, setSelectedSeats] = useState([]);
  const [loading, setLoading] = useState(true);
  const [holding, setHolding] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    api
      .get(`/journeys/${id}/`)
      .then((res) => {
        const j = res.data;
        setJourney(j);
        const stops = j.stops || [];
        if (!boardingStopId && stops.length >= 2) {
          setBoardingStopId(String(stops[0].bus_stop_id));
        }
        if (!destStopId && stops.length >= 2) {
          setDestStopId(String(stops[stops.length - 1].bus_stop_id));
        }
      })
      .catch((err) => setError(extractErrorMessage(err)))
      .finally(() => setLoading(false));
  }, [id]);

  const loadSeats = useCallback(async () => {
    if (!boardingStopId || !destStopId) return;
    setError("");
    try {
      const res = await api.get(
        `/journeys/${id}/seats/?boarding_stop_id=${boardingStopId}&destination_stop_id=${destStopId}`
      );
      setSeatData(res.data);
      setSelectedSeats([]);
    } catch (err) {
      setError(extractErrorMessage(err, "Unable to load seat availability for selected stops."));
      setSeatData(null);
    }
  }, [id, boardingStopId, destStopId]);

  useEffect(() => {
    loadSeats();
  }, [loadSeats]);

  const toggleSeat = (seat) => {
    if (seat.status !== "AVAILABLE") return;
    setSelectedSeats((prev) =>
      prev.some((s) => s.id === seat.id) ? prev.filter((s) => s.id !== seat.id) : [...prev, seat]
    );
  };

  const handleContinueToCheckout = async () => {
    if (selectedSeats.length === 0) {
      setError("Please select at least one available seat.");
      return;
    }
    setHolding(true);
    setError("");
    try {
      const holdRes = await api.post("/seats/hold/", {
        journey_id: Number(id),
        seat_ids: selectedSeats.map((s) => s.id),
        boarding_stop_id: Number(boardingStopId),
        destination_stop_id: Number(destStopId),
      });
      navigate(`/customer/checkout`, {
        state: {
          journey,
          boardingStopId: Number(boardingStopId),
          destinationStopId: Number(destStopId),
          selectedSeats,
          segmentFare: seatData?.segment_fare || journey.base_fare,
          holdToken: holdRes.data.hold_token,
          expiresAt: holdRes.data.expires_at,
        },
      });
    } catch (err) {
      setError(extractErrorMessage(err, "Selected seat could not be locked."));
      loadSeats();
    } finally {
      setHolding(false);
    }
  };

  if (loading) return <LoadingSpinner label="Loading seat layout..." />;
  if (!journey) return <ErrorAlert message={error || "Journey not found."} />;

  const stops = journey.stops || [];
  const selectedBStop = stops.find((s) => String(s.bus_stop_id) === String(boardingStopId));
  const validDestStops = stops.filter((s) => !selectedBStop || s.stop_order > selectedBStop.stop_order);

  // Group seats by row
  const rows = {};
  (seatData?.seats || []).forEach((s) => {
    rows[s.row_number] = rows[s.row_number] || [];
    rows[s.row_number].push(s);
  });

  const is2x1 = seatData?.seat_layout_type === "2+1";

  return (
    <div>
      <h1 style={{ marginTop: 0 }}>Select Seats — {journey.bus_name}</h1>
      <ErrorAlert message={error} onRetry={loadSeats} />

      <div className="card" style={{ marginBottom: "1rem" }}>
        <div className="grid grid-2">
          <div className="form-group" style={{ marginBottom: 0 }}>
            <label className="form-label" htmlFor="seat-board">Boarding Stop</label>
            <select
              id="seat-board"
              className="form-control"
              value={boardingStopId}
              onChange={(e) => {
                const val = e.target.value;
                setBoardingStopId(val);
                const bs = stops.find((s) => String(s.bus_stop_id) === val);
                const ds = stops.find((s) => String(s.bus_stop_id) === String(destStopId));
                if (bs && ds && ds.stop_order <= bs.stop_order) {
                  const nextValid = stops.find((s) => s.stop_order > bs.stop_order);
                  setDestStopId(nextValid ? String(nextValid.bus_stop_id) : "");
                }
              }}
            >
              {stops.slice(0, -1).map((s) => (
                <option key={s.id} value={s.bus_stop_id}>
                  #{s.stop_order} {s.stop_name}
                </option>
              ))}
            </select>
          </div>
          <div className="form-group" style={{ marginBottom: 0 }}>
            <label className="form-label" htmlFor="seat-dest">Destination Stop</label>
            <select
              id="seat-dest"
              className="form-control"
              value={destStopId}
              onChange={(e) => setDestStopId(e.target.value)}
            >
              {validDestStops.map((s) => (
                <option key={s.id} value={s.bus_stop_id}>
                  #{s.stop_order} {s.stop_name}
                </option>
              ))}
            </select>
          </div>
        </div>
      </div>

      <div className="grid grid-2">
        <div className="card">
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "1rem" }}>
            <h3 style={{ margin: 0 }}>Seat Layout ({seatData?.seat_layout_type})</h3>
            <div style={{ display: "flex", gap: "0.75rem", fontSize: "0.78rem" }}>
              <span>Available</span>
              <span style={{ color: "var(--brand-primary)", fontWeight: 700 }}>Selected</span>
              <span style={{ color: "var(--status-warning)", fontWeight: 700 }}>Held</span>
              <span style={{ color: "var(--color-lavender-grey)", fontWeight: 700 }}>Booked</span>
            </div>
          </div>

          <div style={{ display: "flex", flexDirection: "column", gap: "0.55rem" }}>
            {Object.keys(rows)
              .sort((a, b) => Number(a) - Number(b))
              .map((rowNum) => {
                const rowSeats = rows[rowNum].sort((a, b) => a.column_position - b.column_position);
                return (
                  <div key={rowNum} className={is2x1 ? "seat-grid-2x1" : "seat-grid-2x2"}>
                    {rowSeats.slice(0, 2).map((seat) => {
                      const isSel = selectedSeats.some((s) => s.id === seat.id);
                      const cls =
                        seat.status === "BOOKED" ? "booked" : seat.status === "HELD" ? "held" : isSel ? "selected" : "";
                      return (
                        <button
                          key={seat.id}
                          type="button"
                          className={`seat-btn ${cls}`}
                          disabled={seat.status !== "AVAILABLE"}
                          onClick={() => toggleSeat(seat)}
                          aria-label={`Seat ${seat.seat_number} ${seat.status}`}
                        >
                          {seat.seat_number}
                        </button>
                      );
                    })}
                    <div aria-hidden="true" />
                    {rowSeats.slice(2).map((seat) => {
                      const isSel = selectedSeats.some((s) => s.id === seat.id);
                      const cls =
                        seat.status === "BOOKED" ? "booked" : seat.status === "HELD" ? "held" : isSel ? "selected" : "";
                      return (
                        <button
                          key={seat.id}
                          type="button"
                          className={`seat-btn ${cls}`}
                          disabled={seat.status !== "AVAILABLE"}
                          onClick={() => toggleSeat(seat)}
                          aria-label={`Seat ${seat.seat_number} ${seat.status}`}
                        >
                          {seat.seat_number}
                        </button>
                      );
                    })}
                  </div>
                );
              })}
          </div>
        </div>

        <div className="card">
          <h3 style={{ marginTop: 0 }}>Selection Summary</h3>
          <p>
            <strong>Selected Seats:</strong>{" "}
            {selectedSeats.length > 0 ? selectedSeats.map((s) => s.seat_number).join(", ") : "None"}
          </p>
          <p>
            <strong>Fare per Seat:</strong> ₹{seatData?.segment_fare ?? journey.base_fare}
          </p>
          <p style={{ fontSize: "1.25rem", fontWeight: 800 }}>
            Total: ₹{((seatData?.segment_fare || 0) * selectedSeats.length).toFixed(2)}
          </p>
          <button
            type="button"
            className="btn btn-primary"
            style={{ width: "100%" }}
            disabled={selectedSeats.length === 0 || holding}
            onClick={handleContinueToCheckout}
          >
            {holding ? "Locking Seats..." : "Hold Seats & Proceed to Simulated Payment"}
          </button>
        </div>
      </div>
    </div>
  );
}
