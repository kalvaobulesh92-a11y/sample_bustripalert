import { CircleMarker, MapContainer, Polyline, TileLayer, Tooltip } from "react-leaflet";
import "leaflet/dist/leaflet.css";

export default function RouteMap({ route, vehiclePosition = null }) {
  const positions = (route.route_geometry?.coordinates || [])
    .map(([longitude, latitude]) => [Number(latitude), Number(longitude)]);
  const stops = (route.ordered_stops || []).map((item) => ({
    name: item.stop.name,
    latitude: Number(item.stop.latitude),
    longitude: Number(item.stop.longitude),
  })).filter((stop) => Number.isFinite(stop.latitude) && Number.isFinite(stop.longitude));
  const bounds = positions.length ? positions : stops.map((stop) => [stop.latitude, stop.longitude]);

  if (bounds.length < 2) {
    return <p className="data-note">No verified coordinates are available to map for this route.</p>;
  }

  return <MapContainer
    key={route.id}
    className="route-map"
    bounds={bounds}
    scrollWheelZoom={false}
    aria-label={`Map of ${route.name}`}
  >
    <TileLayer
      attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>'
      url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
    />
    {positions.length >= 2 && <Polyline positions={positions} pathOptions={{ color: "#e80000", weight: 4 }} />}
    {stops.map((stop, index) => <CircleMarker
      key={`${stop.name}-${index}`}
      center={[stop.latitude, stop.longitude]}
      radius={index === 0 || index === stops.length - 1 ? 7 : 4}
      pathOptions={{ color: index === 0 || index === stops.length - 1 ? "#e80000" : "#3d3d3d" }}
    ><Tooltip>{stop.name}</Tooltip></CircleMarker>)}
    {vehiclePosition && vehiclePosition.length === 2 && vehiclePosition.every(Number.isFinite) && <CircleMarker
      center={vehiclePosition}
      radius={9}
      pathOptions={{ color: "#117a55", fillColor: "#16a36d", fillOpacity: 1 }}
    ><Tooltip>SIMULATED demo vehicle — not live GPS</Tooltip></CircleMarker>}
  </MapContainer>;
}
