import React, { useEffect, useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { ArrowLeft, Bus, Clock, Navigation } from "lucide-react";
import api, { extractErrorMessage } from "../../services/api";
import { ErrorAlert, InfoBanner, LoadingSpinner, StatusBadge } from "../../components/CommonUI";

export default function BusDetailsPage() {
  const { id } = useParams();
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const [journey, setJourney] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const sourceStopId = searchParams.get("source_stop_id") || "";
  const destStopId = searchParams.get("destination_stop_id") || "";

  useEffect(() => {
    let active = true;
    const qs = new URLSearchParams();
    if (sourceStopId) qs.set("source_stop_id", sourceStopId);
    if (destStopId) qs.set("destination_stop_id", destStopId);
    api
      .get(`/journeys/${id}/${qs.toString() ? `?${qs.toString()}` : ""}`)
      .then((res) => {
        if (active) setJourney(res.data);
      })
      .catch((err) => {
        if (active) setError(extractErrorMessage(err, "Unable to load bus details."));
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [id, sourceStopId, destStopId]);

  if (loading) return <LoadingSpinner label="Loading bus details..." />;
  if (error) return <ErrorAlert message={error} />;
  if (!journey) return null;

  const qs = new URLSearchParams();
  if (sourceStopId) qs.set("source_stop_id", sourceStopId);
  if (destStopId) qs.set("destination_stop_id", destStopId);

  return (
    <div>
      <Link to="/customer/search" className="btn btn-sm btn-outline" style={{ marginBottom: "1rem" }}>
        <ArrowLeft size={15} /> Back to Search
      </Link>

      <div className="card" style={{ marginBottom: "1.25rem" }}>
        <div style={{ display: "flex", flexWrap: "wrap", justifyContent: "space-between", alignItems: "flex-start", gap: "1rem" }}>
          <div>
            <div style={{ display: "flex", alignItems: "center", gap: "0.5rem", flexWrap: "wrap" }}>
              <Bus size={22} style={{ color: "var(--brand-primary)" }} />
              <h1 style={{ margin: 0, fontSize: "1.5rem" }}>{journey.bus_name}</h1>
              <StatusBadge status={journey.status} />
              <StatusBadge status={journey.tracking_status} />
            </div>
            <p style={{ margin: "0.35rem 0", color: "var(--text-secondary)" }}>
              Bus No: <strong>{journey.bus_number}</strong> &middot; Reg: <strong>{journey.registration_number}</strong> &middot; Operator: <strong>{journey.operator_name}</strong>
            </p>
            <p style={{ margin: 0, fontSize: "0.9rem", color: "var(--text-muted)" }}>
              Route: {journey.route_name} &middot; Layout: {journey.seat_layout_type} &middot; Duration:{" "}
              {journey.duration_minutes ? `${Math.floor(journey.duration_minutes / 60)}h ${journey.duration_minutes % 60}m` : "Unavailable"}
            </p>
          </div>

          <div style={{ textAlign: "right" }}>
            {journey.is_bookable ? (
              <>
                <div style={{ fontSize: "1.5rem", fontWeight: 800 }}>₹{journey.segment_fare ?? journey.base_fare}</div>
                <div style={{ fontSize: "0.85rem", color: "var(--text-muted)", marginBottom: "0.65rem" }}>
                  {journey.available_seats_count} seats available
                </div>
                <button
                  type="button"
                  className="btn btn-primary"
                  onClick={() => navigate(`/customer/buses/${journey.id}/seats${qs.toString() ? `?${qs.toString()}` : ""}`)}
                >
                  Select Seats & Book
                </button>
              </>
            ) : (
              <div className="badge badge-warning">RTC Reference Only (Not Bookable)</div>
            )}
          </div>
        </div>
      </div>

      {!journey.is_bookable && (
        <InfoBanner message="This is an official RTC route/schedule reference. BusTripAlert is not an official RTC booking platform and does not display or scrape official RTC seat layouts, availability, or fares." />
      )}

      <div className="grid grid-2">
        <div className="card">
          <h3 style={{ marginTop: 0 }}>Ordered Route & Stops</h3>
          <div style={{ display: "flex", flexDirection: "column", gap: "0.65rem" }}>
            {(journey.stops || []).map((st) => (
              <div key={st.id} style={{ display: "flex", justifyContent: "space-between", alignItems: "center", paddingBottom: "0.55rem", borderBottom: "1px solid var(--border-color)" }}>
                <div>
                  <span className="badge badge-neutral" style={{ marginRight: "0.45rem" }}>#{st.stop_order}</span>
                  <strong>{st.stop_name}</strong>
                  <div style={{ fontSize: "0.8rem", color: "var(--text-muted)" }}>
                    {st.city_name} &middot; {st.distance_from_origin_km} km from origin
                  </div>
                </div>
                <div style={{ textAlign: "right", fontSize: "0.85rem" }}>
                  <div style={{ display: "inline-flex", alignItems: "center", gap: "0.25rem" }}>
                    <Clock size={13} /> {st.scheduled_departure ? new Date(st.scheduled_departure).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }) : "--"}
                  </div>
                  {journey.is_bookable && <div style={{ color: "var(--text-muted)" }}>Fare: ₹{st.fare_from_origin}</div>}
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="card">
          <h3 style={{ marginTop: 0 }}>Tracking & Amenities</h3>
          <p style={{ color: "var(--text-secondary)" }}>
            <strong>Tracking Status:</strong> <StatusBadge status={journey.tracking_status} />
          </p>
          <p style={{ color: "var(--text-secondary)" }}>
            <strong>Last GPS Update:</strong>{" "}
            {journey.last_gps_at ? new Date(journey.last_gps_at).toLocaleString() : "No GPS signal received yet"}
          </p>
          <p style={{ color: "var(--text-secondary)" }}>
            <strong>Departure:</strong> {new Date(journey.departure_datetime).toLocaleString()}
          </p>
          <p style={{ color: "var(--text-secondary)" }}>
            <strong>Planned Arrival:</strong> {new Date(journey.arrival_datetime).toLocaleString()}
          </p>
          {Array.isArray(journey.amenities) && journey.amenities.length > 0 && (
            <div style={{ display: "flex", flexWrap: "wrap", gap: "0.4rem", marginBottom: "1rem" }}>
              {journey.amenities.map((a) => (
                <span key={a} className="badge badge-neutral">{a}</span>
              ))}
            </div>
          )}
          <Link to={`/customer/tracking?journey_id=${journey.id}`} className="btn btn-secondary">
            <Navigation size={15} /> Open Live Map View
          </Link>
        </div>
      </div>
    </div>
  );
}
