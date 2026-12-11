import React, { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import api, { extractErrorMessage } from "../../services/api";
import { useJourneySync } from "../../hooks/useJourneySync";
import { EmptyState, ErrorAlert, LoadingSpinner, StatusBadge, SuccessAlert } from "../../components/CommonUI";
import BusRouteMap from "../../components/BusRouteMap";

export default function ActiveJourneyPage() {
  const [bookings, setBookings] = useState([]);
  const [tracking, setTracking] = useState(null);
  const [protection, setProtection] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [actionMsg, setActionMsg] = useState("");

  const activeBooking = bookings.find((b) => ["CONFIRMED", "BOARDED", "ASSISTANCE_REQUESTED"].includes(b.status)) || bookings[0] || null;

  const loadAll = useCallback(async () => {
    try {
      const [bRes, pRes] = await Promise.all([api.get("/bookings/"), api.get("/protection/sessions/")]);
      const bList = bRes.data || [];
      setBookings(bList);
      const target = bList.find((b) => ["CONFIRMED", "BOARDED", "ASSISTANCE_REQUESTED"].includes(b.status)) || bList[0];
      if (target) {
        const [tRes] = await Promise.all([api.get(`/tracking/${target.journey_id}/`)]);
        setTracking(tRes.data);
        const matchProt = (pRes.data || []).find((p) => p.booking_id === target.id);
        setProtection(matchProt || null);
      }
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  useJourneySync({
    journeyId: activeBooking?.journey_id,
    enabled: Boolean(activeBooking?.journey_id),
    pollIntervalMs: 4000,
    onEvent: (ev) => {
      if (ev?.type === "tracking_update" || ev?.type === "protection_alert" || ev?.type === "journey_completed" || ev?.type === "poll_tick") {
        loadAll();
      }
    },
  });

  const sendAction = async (action) => {
    if (!protection) return;
    setError("");
    setActionMsg("");
    try {
      const res = await api.post("/protection/responses/", {
        protection_session_id: protection.id,
        action,
      });
      setActionMsg(res.data?.response?.system_note || `Action ${action} applied.`);
      loadAll();
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  if (loading) return <LoadingSpinner label="Synchronizing active journey..." />;

  if (!activeBooking) {
    return (
      <EmptyState
        title="No Active Journey"
        description="Book a seat on a verified route to activate live tracking and boarding/destination protection."
        action={<Link to="/customer/search" className="btn btn-primary">Search Buses</Link>}
      />
    );
  }

  return (
    <div>
      <div style={{ display: "flex", flexWrap: "wrap", justifyContent: "space-between", alignItems: "center", gap: "1rem", marginBottom: "1rem" }}>
        <div>
          <h1 style={{ margin: 0 }}>Active Journey — {activeBooking.booking_reference}</h1>
          <p style={{ margin: "0.25rem 0 0", color: "var(--text-secondary)" }}>
            {activeBooking.bus_name} &middot; {activeBooking.boarding_stop_name} &rarr; {activeBooking.destination_stop_name}
          </p>
        </div>
        <StatusBadge status={activeBooking.status} />
      </div>

      <ErrorAlert message={error} onRetry={loadAll} />
      <SuccessAlert message={actionMsg} />

      <div className="grid grid-2" style={{ marginBottom: "1.25rem" }}>
        <div className="card">
          <h3 style={{ marginTop: 0 }}>Live Progress</h3>
          <p>
            <strong>Tracking Status:</strong> <StatusBadge status={tracking?.tracking_status} />
          </p>
          <p><strong>Current Stop:</strong> {tracking?.current_stop_name || "Awaiting GPS"}</p>
          <p><strong>Next Stop:</strong> {tracking?.next_stop_name || "--"}</p>
          <p><strong>Progress:</strong> {tracking?.progress_percentage ?? 0}%</p>
          <p><strong>Boarding Protection:</strong> <StatusBadge status={protection?.boarding_status || "INACTIVE"} /></p>
          <p><strong>Destination Protection:</strong> <StatusBadge status={protection?.destination_status || "INACTIVE"} /></p>
        </div>

        <div className="card">
          <h3 style={{ marginTop: 0 }}>Quick Passenger Actions</h3>
          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "0.6rem" }}>
            <button type="button" className="btn btn-primary btn-sm" onClick={() => sendAction("I_AM_IN_THE_BUS")}>
              I AM IN THE BUS
            </button>
            <button type="button" className="btn btn-secondary btn-sm" onClick={() => sendAction("I_AM_COMING")}>
              I AM COMING
            </button>
            <button type="button" className="btn btn-outline btn-sm" onClick={() => sendAction("I_MISSED_THE_BUS")}>
              I MISSED THE BUS
            </button>
            <button type="button" className="btn btn-outline btn-sm" onClick={() => sendAction("HUMAN_SUPPORT")}>
              HUMAN SUPPORT
            </button>
            <button type="button" className="btn btn-outline btn-sm" onClick={() => sendAction(protection?.is_paused ? "RESUME_ALERTS" : "PAUSE_ALERTS")}>
              {protection?.is_paused ? "RESUME ALERTS" : "PAUSE ALERTS"}
            </button>
            <button type="button" className="btn btn-dark btn-sm" onClick={() => sendAction("CONFIRM_DESTINATION_ALIGHT")}>
              CONFIRM ALIGHTED
            </button>
          </div>
        </div>
      </div>

      <div className="card">
        <h3 style={{ marginTop: 0 }}>Synchronized Route Map</h3>
        <BusRouteMap tracking={tracking} height="380px" />
      </div>
    </div>
  );
}
