import React, { useCallback, useEffect, useState } from "react";
import { Pause, Play, SkipBack, SkipForward, Square, StepForward } from "lucide-react";
import api, { extractErrorMessage } from "../../services/api";
import { ErrorAlert, InfoBanner, LoadingSpinner, StatusBadge, SuccessAlert } from "../../components/CommonUI";
import BusRouteMap from "../../components/BusRouteMap";

export default function InternalDemoPage() {
  const [setupData, setSetupData] = useState(null);
  const [session, setSession] = useState(null);
  const [selectedJourneyId, setSelectedJourneyId] = useState("");
  const [boardingStopId, setBoardingStopId] = useState("");
  const [destStopId, setDestStopId] = useState("");
  const [designatedCustId, setDesignatedCustId] = useState("");
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const loadSetup = useCallback(async () => {
    try {
      const res = await api.get("/internal/demo/setup-options/");
      setSetupData(res.data);
      if (res.data.active_session) {
        setSession(res.data.active_session);
      }
      const journeys = res.data.eligible_journeys || [];
      if (journeys.length > 0 && !selectedJourneyId) {
        const j = journeys[0];
        setSelectedJourneyId(String(j.id));
        if (j.stops?.length >= 2) {
          setBoardingStopId(String(j.stops[Math.min(1, j.stops.length - 2)].bus_stop_id));
          setDestStopId(String(j.stops[j.stops.length - 1].bus_stop_id));
        }
      }
      const custs = res.data.designated_customers || [];
      if (custs.length > 0 && !designatedCustId) {
        setDesignatedCustId(String(custs[0].id));
      }
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [selectedJourneyId, designatedCustId]);

  useEffect(() => {
    loadSetup();
  }, [loadSetup]);

  // Smooth automatic geometry stepping while demo is RUNNING
  useEffect(() => {
    if (session?.status !== "RUNNING") return;
    const timer = setInterval(async () => {
      try {
        const res = await api.post(`/internal/demo/sessions/${session.id}/control/`, { action: "STEP" });
        setSession(res.data);
      } catch {
        // ignore transient step error
      }
    }, 3000);
    return () => clearInterval(timer);
  }, [session?.id, session?.status]);

  const selectedJourney = (setupData?.eligible_journeys || []).find((j) => String(j.id) === String(selectedJourneyId));

  const handleConfigure = async (e) => {
    e.preventDefault();
    setBusy(true);
    setError("");
    setSuccess("");
    try {
      const res = await api.post("/internal/demo/sessions/", {
        journey_id: Number(selectedJourneyId),
        boarding_stop_id: boardingStopId ? Number(boardingStopId) : undefined,
        destination_stop_id: destStopId ? Number(destStopId) : undefined,
        designated_customer_id: designatedCustId ? Number(designatedCustId) : undefined,
        create_demo_booking: true,
      });
      setSession(res.data);
      setSuccess("Demo session configured with isolated demo booking & protection session.");
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const sendControl = async (action, extra = {}) => {
    if (!session) return;
    setBusy(true);
    setError("");
    try {
      const res = await api.post(`/internal/demo/sessions/${session.id}/control/`, { action, ...extra });
      setSession(res.data);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  if (loading) return <LoadingSpinner label="Loading Internal Demo Control..." />;

  const eligibleJourneys = setupData?.eligible_journeys || [];

  return (
    <div>
      <h1 style={{ marginTop: 0 }}>Internal Demo Control Dashboard</h1>
      <InfoBanner message="Protected DEMO-role presentation environment. Shared movement synchronizes to booked Customer Dashboards along verified route geometry while keeping all passenger PII, calls, and SMS strictly private." />
      <ErrorAlert message={error} />
      <SuccessAlert message={success} />

      {eligibleJourneys.length === 0 ? (
        <div className="card">
          <h3>No Eligible Private Journeys Found</h3>
          <p>Demo setup never bypasses eligibility requirements. Complete the following steps first:</p>
          <ul>
            {(setupData?.setup_instructions || []).map((step) => (
              <li key={step}>{step}</li>
            ))}
          </ul>
        </div>
      ) : (
        <form onSubmit={handleConfigure} className="card" style={{ marginBottom: "1.25rem" }}>
          <h3 style={{ marginTop: 0 }}>Configure Demo Scenario</h3>
          <div className="grid grid-4" style={{ alignItems: "end" }}>
            <div className="form-group" style={{ marginBottom: 0 }}>
              <label className="form-label" htmlFor="demo-journey">Verified Private Journey</label>
              <select
                id="demo-journey"
                className="form-control"
                value={selectedJourneyId}
                onChange={(e) => {
                  const val = e.target.value;
                  setSelectedJourneyId(val);
                  const j = eligibleJourneys.find((item) => String(item.id) === val);
                  if (j?.stops?.length >= 2) {
                    setBoardingStopId(String(j.stops[0].bus_stop_id));
                    setDestStopId(String(j.stops[j.stops.length - 1].bus_stop_id));
                  }
                }}
              >
                {eligibleJourneys.map((j) => (
                  <option key={j.id} value={j.id}>
                    {j.service_number} — {j.bus_name} ({j.source_stop_name} &rarr; {j.destination_stop_name})
                  </option>
                ))}
              </select>
            </div>

            <div className="form-group" style={{ marginBottom: 0 }}>
              <label className="form-label" htmlFor="demo-board">Boarding Stop</label>
              <select
                id="demo-board"
                className="form-control"
                value={boardingStopId}
                onChange={(e) => setBoardingStopId(e.target.value)}
              >
                {(selectedJourney?.stops || []).slice(0, -1).map((st) => (
                  <option key={st.id} value={st.bus_stop_id}>
                    #{st.stop_order} {st.stop_name}
                  </option>
                ))}
              </select>
            </div>

            <div className="form-group" style={{ marginBottom: 0 }}>
              <label className="form-label" htmlFor="demo-dest">Passenger Destination</label>
              <select
                id="demo-dest"
                className="form-control"
                value={destStopId}
                onChange={(e) => setDestStopId(e.target.value)}
              >
                {(selectedJourney?.stops || []).map((st) => (
                  <option key={st.id} value={st.bus_stop_id}>
                    #{st.stop_order} {st.stop_name}
                  </option>
                ))}
              </select>
            </div>

            <div className="form-group" style={{ marginBottom: 0 }}>
              <label className="form-label" htmlFor="demo-cust">Designated Demo Customer</label>
              <select
                id="demo-cust"
                className="form-control"
                value={designatedCustId}
                onChange={(e) => setDesignatedCustId(e.target.value)}
              >
                {(setupData?.designated_customers || []).map((c) => (
                  <option key={c.id} value={c.id}>{c.label}</option>
                ))}
              </select>
            </div>
          </div>
          <div style={{ marginTop: "0.9rem" }}>
            <button type="submit" className="btn btn-dark" disabled={busy}>
              Configure / Reset Demo Session
            </button>
          </div>
        </form>
      )}

      {session && (
        <div className="grid" style={{ gap: "1.25rem" }}>
          <div className="card">
            <div style={{ display: "flex", flexWrap: "wrap", justifyContent: "space-between", alignItems: "center", gap: "1rem", marginBottom: "1rem" }}>
              <div>
                <h3 style={{ margin: 0 }}>
                  Session #{session.id} — {session.journey.bus_name} ({session.journey.service_number})
                </h3>
                <div style={{ fontSize: "0.88rem", color: "var(--text-secondary)", marginTop: "0.25rem" }}>
                  Stop #{session.current_stop_order} ({session.tracking?.current_stop_name || "--"}) &rarr; Next: {session.tracking?.next_stop_name || "Terminal"}
                </div>
              </div>
              <StatusBadge status={session.status} />
            </div>

            <div style={{ display: "flex", flexWrap: "wrap", gap: "0.55rem", alignItems: "center" }}>
              <button type="button" className="btn btn-primary btn-sm" disabled={busy} onClick={() => sendControl("START")}>
                <Play size={14} /> START BUS
              </button>
              <button type="button" className="btn btn-secondary btn-sm" disabled={busy} onClick={() => sendControl("STEP")}>
                <StepForward size={14} /> SMOOTH STEP
              </button>
              <button type="button" className="btn btn-dark btn-sm" disabled={busy} onClick={() => sendControl("NEXT_STOP")}>
                <SkipForward size={14} /> NEXT STOP
              </button>
              <button type="button" className="btn btn-outline btn-sm" disabled={busy} onClick={() => sendControl("PREVIOUS_STOP")}>
                <SkipBack size={14} /> PREVIOUS STOP
              </button>
              {session.status === "PAUSED" ? (
                <button type="button" className="btn btn-secondary btn-sm" disabled={busy} onClick={() => sendControl("RESUME")}>
                  <Play size={14} /> RESUME
                </button>
              ) : (
                <button type="button" className="btn btn-outline btn-sm" disabled={busy} onClick={() => sendControl("PAUSE")}>
                  <Pause size={14} /> PAUSE
                </button>
              )}
              <button type="button" className="btn btn-outline btn-sm" disabled={busy} onClick={() => sendControl("END")}>
                <Square size={14} /> END DEMO
              </button>

              <label style={{ display: "inline-flex", alignItems: "center", gap: "0.35rem", marginLeft: "auto", fontSize: "0.86rem", fontWeight: 600 }}>
                Speed:
                <select
                  className="form-control"
                  style={{ width: "auto", padding: "0.28rem 0.55rem" }}
                  value={session.speed_multiplier}
                  onChange={(e) => sendControl("SET_SPEED", { speed_multiplier: Number(e.target.value) })}
                >
                  <option value={0.5}>0.5x</option>
                  <option value={1}>1.0x</option>
                  <option value={2}>2.0x</option>
                  <option value={3}>3.0x</option>
                </select>
              </label>
            </div>
          </div>

          <div className="grid grid-2" style={{ alignItems: "start" }}>
            <div className="card">
              <h3 style={{ marginTop: 0 }}>Demo Route Map</h3>
              <BusRouteMap
                tracking={{
                  ...session.tracking,
                  passenger_points: {
                    boarding_stop: session.boarding_point,
                    destination_stop: session.destination_point,
                  },
                }}
                height="400px"
              />
            </div>

            <div className="grid" style={{ gap: "1rem" }}>
              <div className="card">
                <h3 style={{ marginTop: 0 }}>Anonymized Protection Telemetry</h3>
                <p style={{ fontSize: "0.82rem", color: "var(--text-muted)" }}>
                  {session.anonymized_passenger_stats?.privacy_notice}
                </p>
                <p><strong>Protected Bookings on Journey:</strong> {session.anonymized_passenger_stats?.total_protected_bookings}</p>
                <pre style={{ background: "var(--bg-subtle)", padding: "0.65rem", borderRadius: "8px", fontSize: "0.8rem" }}>
                  {JSON.stringify(
                    {
                      boarding: session.anonymized_passenger_stats?.boarding_status_breakdown,
                      destination: session.anonymized_passenger_stats?.destination_status_breakdown,
                    },
                    null,
                    2
                  )}
                </pre>
              </div>

              <div className="card">
                <h3 style={{ marginTop: 0 }}>Demo Event Timeline</h3>
                <div style={{ maxHeight: "200px", overflowY: "auto", display: "flex", flexDirection: "column", gap: "0.4rem" }}>
                  {(session.event_logs || []).map((ev) => (
                    <div key={ev.id} style={{ fontSize: "0.84rem", padding: "0.4rem 0.6rem", background: "var(--bg-subtle)", borderRadius: "6px" }}>
                      <strong>{ev.event_type}:</strong> {ev.summary}
                    </div>
                  ))}
                </div>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
