import React from "react";
import { Link } from "react-router-dom";
import { BellRing, MapPin, Navigation, PhoneCall, ShieldCheck, Ticket } from "lucide-react";

export default function HomePage() {
  const steps = [
    { icon: MapPin, title: "1. Verified Search", desc: "Pick verified Hyderabad, Telangana, or AP stops with strict route stop ordering." },
    { icon: Ticket, title: "2. Transactional Seat Lock", desc: "Choose 2+2 or 2+1 seats with double-booking protection and simulated checkout." },
    { icon: BellRing, title: "3. Boarding Protection", desc: "Receive multilingual simulated calls & SMS from 4 stops before to 4 stops after your stop." },
    { icon: Navigation, title: "4. Live GPS Tracking", desc: "Follow real-time bus movement on OpenStreetMap with honest signal freshness." },
    { icon: PhoneCall, title: "5. Destination Alerts", desc: "Wake-up alerts at 3 km, 2 km, and arrival so you never overshoot your destination." },
    { icon: ShieldCheck, title: "6. Safe Completion", desc: "Confirm boarding, request controlled grace, or reach human assistance immediately." },
  ];

  return (
    <div>
      <section
        style={{
          background: "linear-gradient(135deg, #000000 0%, #3d3d3d 65%, #e80000 135%)",
          color: "#ffffff",
          padding: "4.25rem 0",
        }}
      >
        <div className="container">
          <span
            style={{
              display: "inline-block",
              background: "var(--color-powder-petal)",
              color: "#000000",
              fontWeight: 700,
              fontSize: "0.8rem",
              padding: "0.28rem 0.75rem",
              borderRadius: "999px",
              marginBottom: "1rem",
            }}
          >
            HYDERABAD &bull; TELANGANA &bull; ANDHRA PRADESH
          </span>
          <h1 style={{ fontSize: "clamp(2rem, 4vw, 3.1rem)", lineHeight: 1.15, margin: "0 0 1rem", maxWidth: "740px" }}>
            BusTripAlert — Never Miss Your Bus Again!
          </h1>
          <p style={{ fontSize: "1.1rem", color: "#e5e5e5", maxWidth: "660px", margin: "0 0 1.75rem" }}>
            A complete Smart Bus Journey Protection and Travel Assistance Platform protecting passengers from seat booking
            through boarding, live route tracking, and destination arrival.
          </p>
          <div style={{ display: "flex", flexWrap: "wrap", gap: "0.85rem" }}>
            <Link to="/search" className="btn btn-primary">
              Search Verified Buses
            </Link>
            <Link to="/register" className="btn btn-secondary">
              Create Passenger Account
            </Link>
            <Link to="/how-it-works" className="btn btn-outline" style={{ color: "#ffffff", borderColor: "rgba(255,255,255,0.4)" }}>
              How Protection Works
            </Link>
          </div>
        </div>
      </section>

      <section className="container" style={{ paddingTop: "3rem" }}>
        <h2 style={{ marginBottom: "0.4rem" }}>End-to-End Journey Protection</h2>
        <p style={{ color: "var(--text-muted)", marginTop: 0, marginBottom: "1.5rem" }}>
          Built for passengers who cannot afford to miss boarding or oversleep past their stop.
        </p>
        <div className="grid grid-3">
          {steps.map((s) => {
            const Icon = s.icon;
            return (
              <div key={s.title} className="card">
                <div
                  style={{
                    width: "40px",
                    height: "40px",
                    borderRadius: "10px",
                    background: "var(--bg-accent-soft)",
                    color: "var(--brand-primary)",
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "center",
                    marginBottom: "0.85rem",
                  }}
                >
                  <Icon size={20} />
                </div>
                <h3 style={{ margin: "0 0 0.4rem", fontSize: "1.02rem" }}>{s.title}</h3>
                <p style={{ margin: 0, color: "var(--text-secondary)", fontSize: "0.9rem" }}>{s.desc}</p>
              </div>
            );
          })}
        </div>
      </section>

      <section className="container" style={{ paddingTop: "2.5rem" }}>
        <div className="card" style={{ background: "var(--bg-accent-soft)", borderColor: "transparent", display: "flex", flexWrap: "wrap", justifyContent: "space-between", alignItems: "center", gap: "1rem" }}>
          <div>
            <h3 style={{ margin: "0 0 0.3rem" }}>Multilingual AI Voice & SMS Alerts (English, Telugu, Hindi, Urdu)</h3>
            <p style={{ margin: 0, color: "var(--color-gunmetal)" }}>
              Simulated incoming call & SMS alerts ensure zero telecom failure and clear passenger confirmation actions.
            </p>
          </div>
          <Link to="/register" className="btn btn-dark">
            Get Protected Today
          </Link>
        </div>
      </section>
    </div>
  );
}
