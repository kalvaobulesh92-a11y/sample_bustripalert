import { CircleMarker, MapContainer, Polyline, TileLayer, Tooltip } from "react-leaflet";
import "leaflet/dist/leaflet.css";

function distanceMeters(first, second) {
  const radians = (degrees) => degrees * Math.PI / 180;
  const deltaLatitude = radians(second[0] - first[0]);
  const deltaLongitude = radians(second[1] - first[1]);
  const latitudeA = radians(first[0]);
  const latitudeB = radians(second[0]);
  const haversine = Math.sin(deltaLatitude / 2) ** 2
    + Math.cos(latitudeA) * Math.cos(latitudeB) * Math.sin(deltaLongitude / 2) ** 2;
  return 6_371_000 * 2 * Math.asin(Math.sqrt(haversine));
}

function splitRouteByDistance(positions, progressPercent) {
  if (!Number.isFinite(progressPercent) || progressPercent <= 0) {
    return { completed: [], remaining: positions };
  }
  if (progressPercent >= 100) {
    return { completed: positions, remaining: [] };
  }
  const segmentDistances = positions.slice(1).map((position, index) => (
    distanceMeters(positions[index], position)
  ));
  const totalDistance = segmentDistances.reduce((total, distance) => total + distance, 0);
  if (totalDistance <= 0) {
    return { completed: [], remaining: positions };
  }

  const targetDistance = totalDistance * progressPercent / 100;
  let distanceTravelled = 0;
  for (let index = 0; index < segmentDistances.length; index += 1) {
    const segmentDistance = segmentDistances[index];
    if (distanceTravelled + segmentDistance >= targetDistance && segmentDistance > 0) {
      const fraction = (targetDistance - distanceTravelled) / segmentDistance;
      const splitPosition = [
        positions[index][0] + (positions[index + 1][0] - positions[index][0]) * fraction,
        positions[index][1] + (positions[index + 1][1] - positions[index][1]) * fraction,
      ];
      return {
        completed: [...positions.slice(0, index + 1), splitPosition],
        remaining: [splitPosition, ...positions.slice(index + 1)],
      };
    }
    distanceTravelled += segmentDistance;
  }
  return { completed: positions, remaining: [] };
}

export default function RouteMap({
  route,
  vehiclePosition = null,
  routeProgressPercent = null,
  boardingStopId = null,
  destinationStopId = null,
  currentStopIndex = null,
  targetStopIndex = null,
}) {
  const positions = (route.route_geometry?.coordinates || [])
    .map(([longitude, latitude]) => [Number(latitude), Number(longitude)]);
  const routeSegments = splitRouteByDistance(positions, Number(routeProgressPercent));
  const stops = (route.ordered_stops || []).map((item) => ({
    id: item.stop.id,
    name: item.stop.name,
    latitude: Number(item.stop.latitude),
    longitude: Number(item.stop.longitude),
  })).filter((stop) => Number.isFinite(stop.latitude) && Number.isFinite(stop.longitude));
  const bounds = positions.length ? positions : stops.map((stop) => [stop.latitude, stop.longitude]);

  if (bounds.length < 2) {
    return <p className="data-note">No verified coordinates are available to map for this route.</p>;
  }

  return <div className="demo-route-map">
    <MapContainer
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
      {positions.length >= 2 && routeSegments.completed.length >= 2 && <Polyline
        positions={routeSegments.completed}
        pathOptions={{ color: "#59656f", weight: 4 }}
      />}
      {positions.length >= 2 && routeSegments.remaining.length >= 2 && <Polyline
        positions={routeSegments.remaining}
        pathOptions={{ color: "#e80000", weight: 4 }}
      />}
      {positions.length >= 2 && !Number.isFinite(Number(routeProgressPercent)) && <Polyline
        positions={positions}
        pathOptions={{ color: "#e80000", weight: 4 }}
      />}
      {stops.map((stop, index) => {
        const isBoarding = boardingStopId != null && String(stop.id) === String(boardingStopId);
        const isDestination = destinationStopId != null && String(stop.id) === String(destinationStopId);
        const isCurrent = currentStopIndex != null && index === currentStopIndex;
        const isNext = targetStopIndex != null && index === targetStopIndex && !isCurrent;
        const color = isBoarding ? "#1755ae"
          : isDestination ? "#9b3b96"
            : isCurrent ? "#117a55"
              : isNext ? "#b36b00"
                : index === 0 || index === stops.length - 1 ? "#e80000" : "#3d3d3d";
        const label = [
          stop.name,
          isBoarding && "Passenger boarding",
          isDestination && "Passenger destination",
          isCurrent && "Current stop",
          isNext && "Next stop",
        ].filter(Boolean).join(" · ");
        return <CircleMarker
          key={`${stop.id}-${index}`}
          center={[stop.latitude, stop.longitude]}
          radius={isBoarding || isDestination || isCurrent || isNext
            ? 8
            : index === 0 || index === stops.length - 1 ? 7 : 4}
          pathOptions={{ color, fillColor: color, fillOpacity: 0.9 }}
        ><Tooltip>{label}</Tooltip></CircleMarker>;
      })}
      {vehiclePosition && vehiclePosition.length === 2 && vehiclePosition.every(Number.isFinite) && <CircleMarker
        center={vehiclePosition}
        radius={9}
        pathOptions={{ color: "#117a55", fillColor: "#16a36d", fillOpacity: 1 }}
      ><Tooltip>SIMULATED demo vehicle — not live GPS</Tooltip></CircleMarker>}
    </MapContainer>
    <p className="map-legend" aria-label="Route map legend">
      Completed route: gray · Remaining route: red · Simulated vehicle: green
      {(boardingStopId != null || destinationStopId != null) && " · Boarding stop: blue · Passenger destination: purple"}
    </p>
  </div>;
}
