import React, { useEffect, useRef } from "react";
import L from "leaflet";
import "leaflet/dist/leaflet.css";

function makeDotIcon(color, label = "", size = 14) {
  return L.divIcon({
    className: "bta-map-pin",
    html: `<div style="display:flex;align-items:center;gap:4px;">
      <span style="width:${size}px;height:${size}px;border-radius:50%;background:${color};border:2px solid #ffffff;box-shadow:0 1px 4px rgba(0,0,0,0.45);display:inline-block;"></span>
      ${label ? `<span style="background:#000;color:#fff;padding:1px 5px;border-radius:4px;font-size:10px;font-weight:700;white-space:nowrap;">${label}</span>` : ""}
    </div>`,
    iconSize: [size, size],
    iconAnchor: [size / 2, size / 2],
  });
}

export default function BusRouteMap({ tracking, routePreview = null, height = "380px", userCoords = null }) {
  const containerRef = useRef(null);
  const mapRef = useRef(null);
  const layerGroupRef = useRef(null);

  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;
    const map = L.map(containerRef.current, {
      center: [17.385044, 78.486671], // Hyderabad center
      zoom: 11,
    });
    L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
      attribution: "&copy; OpenStreetMap contributors",
      maxZoom: 19,
    }).addTo(map);
    const group = L.layerGroup().addTo(map);
    mapRef.current = map;
    layerGroupRef.current = group;

    return () => {
      map.remove();
      mapRef.current = null;
      layerGroupRef.current = null;
    };
  }, []);

  useEffect(() => {
    const map = mapRef.current;
    const group = layerGroupRef.current;
    if (!map || !group || (!tracking && !routePreview)) return;

    group.clearLayers();
    const bounds = [];
    const hasVerifiedRouteGeometry = tracking?.route_geometry_status === "VERIFIED";

    if (routePreview) {
      if (
        routePreview.geometry_status === "VERIFIED" &&
        Array.isArray(routePreview.geometry) &&
        routePreview.geometry.length > 1
      ) {
        L.polyline(routePreview.geometry, { color: "#9c9aa4", weight: 4 }).addTo(group);
        routePreview.geometry.forEach((point) => bounds.push(point));
      }

      (routePreview.stops || []).forEach((stop) => {
        const point = [Number(stop.latitude), Number(stop.longitude)];
        bounds.push(point);
        L.marker(point, {
          icon: makeDotIcon("#7a7a7a", `#${stop.stop_order}`, 10),
        })
          .bindPopup(`<strong>#${stop.stop_order} ${stop.stop_name}</strong>`)
          .addTo(group);
      });

      if (bounds.length > 0) {
        map.fitBounds(bounds, { padding: [30, 30], maxZoom: 13 });
      }
      return;
    }

    if (hasVerifiedRouteGeometry && Array.isArray(tracking.remaining_route) && tracking.remaining_route.length > 1) {
      L.polyline(tracking.remaining_route, { color: "#9c9aa4", weight: 4, dashArray: "6 6" }).addTo(group);
      tracking.remaining_route.forEach((pt) => bounds.push(pt));
    } else if (hasVerifiedRouteGeometry && Array.isArray(tracking.route_geometry) && tracking.route_geometry.length > 1) {
      L.polyline(tracking.route_geometry, { color: "#9c9aa4", weight: 4 }).addTo(group);
      tracking.route_geometry.forEach((pt) => bounds.push(pt));
    }

    if (hasVerifiedRouteGeometry && Array.isArray(tracking.completed_route) && tracking.completed_route.length > 1) {
      L.polyline(tracking.completed_route, { color: "#16794c", weight: 5 }).addTo(group);
      tracking.completed_route.forEach((pt) => bounds.push(pt));
    }

    if (Array.isArray(tracking.stops)) {
      tracking.stops.forEach((st) => {
        const pt = [st.latitude, st.longitude];
        bounds.push(pt);
        const isCurrent = tracking.current_stop_order === st.stop_order;
        L.marker(pt, {
          icon: makeDotIcon(isCurrent ? "#3d3d3d" : "#7a7a7a", "", isCurrent ? 14 : 10),
        })
          .bindPopup(`<strong>#${st.stop_order} ${st.stop_name}</strong>`)
          .addTo(group);
      });
    }

    if (tracking.passenger_points?.boarding_stop) {
      const bp = tracking.passenger_points.boarding_stop;
      L.marker([bp.latitude, bp.longitude], { icon: makeDotIcon("#1d4ed8", "BOARDING", 15) })
        .bindPopup(`<strong>Your Boarding Point:</strong> ${bp.name}`)
        .addTo(group);
    }
    if (tracking.passenger_points?.destination_stop) {
      const dp = tracking.passenger_points.destination_stop;
      L.marker([dp.latitude, dp.longitude], { icon: makeDotIcon("#16794c", "DESTINATION", 15) })
        .bindPopup(`<strong>Your Destination:</strong> ${dp.name}`)
        .addTo(group);
    }

    // Only plot live bus marker when real/demo coordinates exist and tracking is not UNAVAILABLE
    if (
      tracking.current_latitude != null &&
      tracking.current_longitude != null &&
      tracking.tracking_status !== "UNAVAILABLE"
    ) {
      const busPt = [tracking.current_latitude, tracking.current_longitude];
      bounds.push(busPt);
      L.marker(busPt, { icon: makeDotIcon("#e80000", "BUS", 18) })
        .bindPopup(
          `<strong>${tracking.bus_name || "Bus"}</strong><br/>Status: ${tracking.tracking_status}<br/>Current Stop: ${tracking.current_stop_name || "In transit"}`
        )
        .addTo(group);
    }

    if (userCoords?.lat && userCoords?.lng) {
      const uPt = [userCoords.lat, userCoords.lng];
      bounds.push(uPt);
      L.marker(uPt, { icon: makeDotIcon("#000000", "YOU", 13) })
        .bindPopup("Your browser geolocation")
        .addTo(group);
    }

    if (bounds.length > 0) {
      map.fitBounds(bounds, { padding: [30, 30], maxZoom: 13 });
    }
  }, [tracking, routePreview, userCoords]);

  return (
    <div>
      {routePreview && routePreview.geometry_status !== "VERIFIED" && (
        <div className="alert-banner warning" style={{ marginBottom: "0.75rem" }}>
          Route path geometry is {String(routePreview.geometry_status || "UNVERIFIED").toLowerCase()}. Showing stop locations only; no road path is implied.
        </div>
      )}
      {tracking && tracking.route_geometry_status !== "VERIFIED" && (
        <div className="alert-banner warning" style={{ marginBottom: "0.75rem" }}>
          Route path geometry is {String(tracking.route_geometry_status || "UNVERIFIED").toLowerCase()}. Showing stop locations only; no road path is implied.
        </div>
      )}
      {tracking?.tracking_status === "UNAVAILABLE" && (
        <div className="alert-banner warning" style={{ marginBottom: "0.75rem" }}>
          Live GPS is currently unavailable for this bus. No bus position is being shown.
        </div>
      )}
      {tracking?.tracking_status === "STALE" && (
        <div className="alert-banner warning" style={{ marginBottom: "0.75rem" }}>
          GPS signal is stale (last update: {tracking.last_gps_at ? new Date(tracking.last_gps_at).toLocaleTimeString() : "unknown"}).
        </div>
      )}
      <div
        ref={containerRef}
        aria-label="Bus Route and Live Tracking Map"
        style={{
          width: "100%",
          height,
          borderRadius: "12px",
          border: "1px solid var(--border-color)",
          overflow: "hidden",
          zIndex: 1,
        }}
      />
    </div>
  );
}
