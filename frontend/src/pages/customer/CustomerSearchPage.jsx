import React from "react";
import BusSearchPanel from "../../features/journeys/BusSearchPanel";

export default function CustomerSearchPage() {
  return (
    <div>
      <h1 style={{ marginTop: 0, marginBottom: "0.35rem" }}>Search Buses</h1>
      <p style={{ color: "var(--text-muted)", marginTop: 0, marginBottom: "1.2rem" }}>
        Choose verified source and destination stops along the route, or search by bus number, registration, operator, or RTC service code.
      </p>
      <BusSearchPanel baseDetailPath="/customer/buses" allowBooking={true} />
    </div>
  );
}
