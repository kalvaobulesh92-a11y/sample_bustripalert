import React from "react";
import BusSearchPanel from "../../features/journeys/BusSearchPanel";
import { useAuth } from "../../context/AuthContext";

export default function PublicSearchPage() {
  const { user } = useAuth();
  return (
    <div className="container" style={{ paddingTop: "2rem" }}>
      <h1 style={{ marginTop: 0, marginBottom: "0.35rem" }}>Search Verified Buses</h1>
      <p style={{ color: "var(--text-muted)", marginTop: 0, marginBottom: "1.25rem" }}>
        Select a verified source stop and valid downstream destination, or search by bus number, registration, fleet, or RTC service reference.
      </p>
      <BusSearchPanel
        baseDetailPath="/customer/buses"
        allowBooking={user?.role === "CUSTOMER"}
      />
    </div>
  );
}
