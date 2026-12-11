import React from "react";
import { Link } from "react-router-dom";

export default function HowItWorksPage() {
  return (
    <div className="container" style={{ paddingTop: "2.5rem", maxWidth: "920px" }}>
      <h1 style={{ marginTop: 0 }}>How BusTripAlert Works</h1>
      <div className="grid grid-2">
        <div className="card">
          <h3>Boarding Protection (-4 to +4 Stops)</h3>
          <p style={{ color: "var(--text-secondary)" }}>
            As your bus approaches your boarding stop, BusTripAlert triggers up to 9 simulated incoming AI voice calls and
            9 simulated SMS alerts in your preferred language (English, Telugu, Hindi, or Urdu).
          </p>
          <p style={{ color: "var(--text-secondary)", marginBottom: 0 }}>
            Tap <strong>I AM IN THE BUS</strong> to stop boarding alerts, <strong>I AM COMING</strong> for controlled grace tracking (without false promises that the bus will wait), or <strong>I MISSED THE BUS</strong> for instant human assistance.
          </p>
        </div>
        <div className="card">
          <h3>Destination Protection (3 km, 2 km & Arrival)</h3>
          <p style={{ color: "var(--text-secondary)" }}>
            Once boarded, BusTripAlert monitors live GPS against your chosen destination coordinates. Alerts trigger at 3 km before destination, 2 km before destination, and upon stop arrival.
          </p>
          <p style={{ color: "var(--text-secondary)", marginBottom: 0 }}>
            Your journey automatically completes when the bus reaches your selected destination stop.
          </p>
        </div>
      </div>
      <div style={{ marginTop: "1.5rem" }}>
        <Link to="/search" className="btn btn-primary">
          Try Searching Verified Routes
        </Link>
      </div>
    </div>
  );
}
