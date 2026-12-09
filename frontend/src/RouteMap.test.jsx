import { createElement } from "react";
import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import "@testing-library/jest-dom/vitest";

vi.mock("react-leaflet", () => ({
  CircleMarker: ({ center, children, pathOptions }) => createElement(
    "div",
    {
      "data-testid": "route-marker",
      "data-center": JSON.stringify(center),
      "data-color": pathOptions.color,
    },
    children,
  ),
  MapContainer: ({ children }) => createElement("div", { "data-testid": "map" }, children),
  Polyline: ({ positions, pathOptions }) => createElement("div", {
    "data-testid": "route-segment",
    "data-color": pathOptions.color,
    "data-positions": JSON.stringify(positions),
  }),
  TileLayer: () => null,
  Tooltip: ({ children }) => createElement("span", null, children),
}));

import RouteMap from "./RouteMap.jsx";

describe("RouteMap", () => {
  it("marks selected passenger stops and splits completed and remaining route by distance", () => {
    render(<RouteMap
      route={{
        id: 1,
        name: "Demo route",
        route_geometry: {
          type: "LineString",
          coordinates: [[0, 0], [1, 0], [10, 0]],
        },
        ordered_stops: [
          { stop: { id: 21, name: "Origin", latitude: 0, longitude: 0 } },
          { stop: { id: 22, name: "Boarding", latitude: 0, longitude: 1 } },
          { stop: { id: 23, name: "Destination", latitude: 0, longitude: 10 } },
        ],
      }}
      routeProgressPercent={50}
      boardingStopId={22}
      destinationStopId={23}
      currentStopIndex={1}
      targetStopIndex={2}
    />);

    const segments = screen.getAllByTestId("route-segment");
    expect(segments).toHaveLength(2);
    expect(segments[0]).toHaveAttribute("data-color", "#59656f");
    expect(segments[1]).toHaveAttribute("data-color", "#e80000");
    const completed = JSON.parse(segments[0].getAttribute("data-positions"));
    const remaining = JSON.parse(segments[1].getAttribute("data-positions"));
    expect(completed.at(-1)).toEqual(remaining[0]);
    expect(completed.at(-1)[1]).toBeGreaterThan(4.9);
    expect(completed.at(-1)[1]).toBeLessThan(5.1);
    expect(screen.getByText(/Passenger boarding/)).toBeInTheDocument();
    expect(screen.getAllByText(/Passenger destination/)).toHaveLength(2);
    expect(screen.getByLabelText("Route map legend")).toHaveTextContent("Boarding stop: blue");
  });
});
