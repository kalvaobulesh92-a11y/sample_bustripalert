import React from "react";

export default function AboutPage() {
  return (
    <div className="container" style={{ paddingTop: "2.5rem", maxWidth: "880px" }}>
      <div className="card">
        <h1 style={{ marginTop: 0 }}>About BusTripAlert</h1>
        <p style={{ color: "var(--text-secondary)", fontSize: "1.02rem" }}>
          BusTripAlert exists to solve two real-world travel anxieties across Hyderabad, Telangana, and Andhra Pradesh:
          missing an approaching bus at highway/city pickup points, and missing your drop-off stop during night or long-distance travel.
        </p>
        <h3>Our Core Principles</h3>
        <ul style={{ color: "var(--text-secondary)", lineHeight: 1.8 }}>
          <li><strong>Verified Geography Only:</strong> Every bus station, city stop, and operator pickup point is admin-verified with real coordinates.</li>
          <li><strong>Honest GPS Tracking:</strong> When live GPS is unavailable or stale, BusTripAlert tells you clearly instead of inventing positions.</li>
          <li><strong>Idempotent Journey Protection:</strong> Stop-aware boarding alerts (-4 to +4 stops) and distance-aware destination alerts (3 km, 2 km, arrival).</li>
          <li><strong>Independent RTC Attribution:</strong> TGSRTC and APSRTC open-data route references are strictly separated from private operator seat bookings.</li>
        </ul>
      </div>
    </div>
  );
}
