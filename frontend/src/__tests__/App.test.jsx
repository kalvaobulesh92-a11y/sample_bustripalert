import React from "react";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { vi, describe, it, expect, beforeEach } from "vitest";

import App from "../App";
import { AuthProvider } from "../context/AuthContext";
import { ThemeProvider } from "../context/ThemeContext";
import BusSearchPanel from "../features/journeys/BusSearchPanel";
import IncomingCallModal from "../components/IncomingCallModal";
import OperatorDashboardPage from "../pages/operator/OperatorDashboardPage";
import OperatorCreateJourneyPage from "../pages/operator/OperatorCreateJourneyPage";
import api from "../services/api";

vi.mock("../services/api", async () => {
  const actual = await vi.importActual("../services/api");
  return {
    ...actual,
    default: {
      get: vi.fn(),
      post: vi.fn(),
      patch: vi.fn(),
      interceptors: { request: { use: vi.fn() }, response: { use: vi.fn() } },
    },
  };
});

vi.mock("../components/BusRouteMap", () => ({
  default: () => <div data-testid="route-map-preview" />,
}));

describe("BusTripAlert Frontend Verification", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    localStorage.clear();
  });

  it("renders public homepage without exposing internal demo or admin navigation", () => {
    render(
      <MemoryRouter initialEntries={["/"]}>
        <ThemeProvider>
          <AuthProvider>
            <App />
          </AuthProvider>
        </ThemeProvider>
      </MemoryRouter>
    );

    expect(
      screen.getByRole("heading", { name: /BusTripAlert — Never Miss Your Bus Again!/i })
    ).toBeInTheDocument();
    expect(screen.queryByText(/Internal Demo/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/Audit Logs/i)).not.toBeInTheDocument();
  });

  it("validates password mismatch on public registration form", async () => {
    render(
      <MemoryRouter initialEntries={["/register"]}>
        <ThemeProvider>
          <AuthProvider>
            <App />
          </AuthProvider>
        </ThemeProvider>
      </MemoryRouter>
    );

    fireEvent.change(screen.getByLabelText(/Full Name/i), { target: { value: "Test User" } });
    fireEvent.change(screen.getByLabelText(/Phone Number/i), { target: { value: "+919876543210" } });
    fireEvent.change(screen.getByLabelText(/^Email/i), { target: { value: "test@example.com" } });
    fireEvent.change(screen.getByLabelText(/^Password$/i), { target: { value: "Password@123" } });
    fireEvent.change(screen.getByLabelText(/Confirm Password/i), { target: { value: "Mismatch@123" } });
    fireEvent.click(screen.getByRole("button", { name: /Register as Customer/i }));

    expect(await screen.findByRole("alert")).toHaveTextContent(/do not match/i);
  });

  it("refreshes valid destination options when source stop changes", async () => {
    api.get.mockImplementation((url) => {
      if (url === "/journeys/locations/") {
        return Promise.resolve({
          data: {
            sources: [
              { id: 1, name: "MGBS", city_name: "Hyderabad" },
              { id: 2, name: "Miyapur", city_name: "Hyderabad" },
              { id: 3, name: "Vijayawada PNBS", city_name: "Vijayawada" },
            ],
            destinations: [
              { id: 1, name: "MGBS", city_name: "Hyderabad" },
              { id: 2, name: "Miyapur", city_name: "Hyderabad" },
              { id: 3, name: "Vijayawada PNBS", city_name: "Vijayawada" },
            ],
          },
        });
      }
      if (url.includes("source_stop_id=1")) {
        return Promise.resolve({
          data: {
            sources: [],
            destinations: [{ id: 3, name: "Vijayawada PNBS", city_name: "Vijayawada" }],
          },
        });
      }
      return Promise.resolve({ data: { count: 0, results: [] } });
    });

    render(
      <MemoryRouter>
        <BusSearchPanel />
      </MemoryRouter>
    );

    const sourceSelect = await screen.findByLabelText(/Verified Source Stop/i);
    await waitFor(() => expect(sourceSelect.disabled).toBe(false));

    fireEvent.change(sourceSelect, { target: { value: "1" } });

    await waitFor(() => {
      const destSelect = screen.getByLabelText(/Valid Destination Stop/i);
      const options = Array.from(destSelect.options).map((o) => o.text);
      expect(options.some((t) => t.includes("Vijayawada PNBS"))).toBe(true);
      expect(options.some((t) => t.includes("Miyapur"))).toBe(false);
    });

    // Test partial case-insensitive location autocomplete filtering
    const filterInput = screen.getByLabelText(/Filter source stops/i);
    fireEvent.change(filterInput, { target: { value: "miya" } });
    const filteredSourceOpts = Array.from(sourceSelect.options).map((o) => o.text);
    expect(filteredSourceOpts.some((t) => t.includes("Miyapur"))).toBe(true);
    expect(filteredSourceOpts.some((t) => t.includes("Vijayawada"))).toBe(false);
  });

  it("clears destination synchronously without error when source is changed to match destination", async () => {
    api.get.mockImplementation((url) => {
      if (url === "/journeys/locations/") {
        return Promise.resolve({
          data: {
            sources: [
              { id: 1, name: "MGBS", city_name: "Hyderabad" },
              { id: 3, name: "Vijayawada PNBS", city_name: "Vijayawada" },
            ],
            destinations: [
              { id: 1, name: "MGBS", city_name: "Hyderabad" },
              { id: 3, name: "Vijayawada PNBS", city_name: "Vijayawada" },
            ],
          },
        });
      }
      if (url.includes("source_stop_id=3")) {
        return Promise.resolve({ data: { sources: [], destinations: [] } });
      }
      return Promise.resolve({ data: { count: 0, results: [] } });
    });

    render(
      <MemoryRouter>
        <BusSearchPanel />
      </MemoryRouter>
    );

    const destSelect = await screen.findByLabelText(/Valid Destination Stop/i);
    const sourceSelect = await screen.findByLabelText(/Verified Source Stop/i);
    await waitFor(() => expect(sourceSelect.disabled).toBe(false));

    fireEvent.change(destSelect, { target: { value: "3" } });
    expect(destSelect.value).toBe("3");

    fireEvent.change(sourceSelect, { target: { value: "3" } });
    await waitFor(() => expect(destSelect.value).toBe(""));
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("renders simulated incoming call modal clearly labelled as simulated", async () => {
    api.post.mockResolvedValue({ data: { status: "ANSWERED" } });
    const mockCall = {
      id: 10,
      protection_session: 5,
      stage_code: "B_MINUS_1",
      language: "en",
      script_text: "BusTripAlert urgent alert: Bus is 1 stop away.",
      status: "RINGING",
    };

    render(<IncomingCallModal call={mockCall} onClose={vi.fn()} onUpdated={vi.fn()} />);
    expect(screen.getByText(/SIMULATED AI CALL/i)).toBeInTheDocument();
    expect(screen.getByText(/no real telecom call placed/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Answer Call/i }));
    expect(await screen.findByRole("button", { name: /I AM IN THE BUS/i })).toBeInTheDocument();
  });

  it("renders clear pending-verification banner on OperatorDashboardPage for new pending operator", async () => {
    api.get.mockImplementation((url) => {
      if (url === "/operator/profile/") {
        return Promise.resolve({
          data: { id: 9, company_name: "New Pending Travels", verification_status: "PENDING" },
        });
      }
      return Promise.resolve({ data: [] });
    });

    render(
      <MemoryRouter>
        <OperatorDashboardPage />
      </MemoryRouter>
    );

    expect(await screen.findByText(/New Pending Travels/i)).toBeInTheDocument();
    expect(screen.getByText(/pending Admin verification/i)).toBeInTheDocument();
    expect(screen.queryByText(/No Operator matches the given query/i)).not.toBeInTheDocument();
  });

  it("searches backend routes and loads ordered stops when an operator selects a route", async () => {
    api.get.mockImplementation((url) => {
      if (url === "/operator/buses/") {
        return Promise.resolve({ data: [{ id: 1, bus_name: "Coach", registration_number: "TS09AA0001", is_active: true, verification_status: "VERIFIED" }] });
      }
      if (url === "/geography/routes/") {
        return Promise.resolve({
          data: [
            {
              id: 1,
              code: "HYD-VJA",
              name: "Hyderabad to Vijayawada",
              origin_name: "MGBS",
              origin_city_name: "Hyderabad",
              origin_state_name: "Telangana",
              destination_name: "PNBS",
              destination_city_name: "Vijayawada",
              destination_state_name: "Andhra Pradesh",
              geometry_status: "UNVERIFIED",
              geometry: [],
            },
            {
              id: 2,
              code: "KUR-HYD",
              name: "Kurnool to Hyderabad",
              origin_name: "Kurnool Bus Station",
              origin_city_name: "Kurnool",
              origin_state_name: "Andhra Pradesh",
              destination_name: "MGBS",
              destination_city_name: "Hyderabad",
              destination_state_name: "Telangana",
              geometry_status: "UNAVAILABLE",
              geometry: [],
            },
          ],
        });
      }
      if (url === "/geography/routes/1/stops/") {
        return Promise.resolve({
          data: [
            { id: 1, bus_stop_id: 11, stop_name: "MGBS", stop_order: 1, city_name: "Hyderabad", latitude: "17.3", longitude: "78.4" },
            { id: 2, bus_stop_id: 12, stop_name: "PNBS", stop_order: 2, city_name: "Vijayawada", latitude: "16.5", longitude: "80.6" },
          ],
        });
      }
      if (url === "/geography/routes/2/stops/") {
        return Promise.resolve({
          data: [
            { id: 3, bus_stop_id: 21, stop_name: "Kurnool Bus Station", stop_order: 1, city_name: "Kurnool", latitude: "15.8", longitude: "78.0" },
            { id: 4, bus_stop_id: 22, stop_name: "MGBS", stop_order: 2, city_name: "Hyderabad", latitude: "17.3", longitude: "78.4" },
          ],
        });
      }
      return Promise.resolve({ data: [] });
    });

    render(
      <MemoryRouter>
        <OperatorCreateJourneyPage />
      </MemoryRouter>
    );

    const routeSelect = await screen.findByLabelText("Approved Route");
    await screen.findByText(/MGBS \(Hyderabad\)/);
    fireEvent.change(screen.getByLabelText("Search approved routes"), { target: { value: "kurnool" } });

    expect(Array.from(routeSelect.options).map((option) => option.text).join(" ")).toMatch(/KUR-HYD/);
    fireEvent.change(routeSelect, { target: { value: "2" } });

    expect(await screen.findByText(/Kurnool Bus Station \(Kurnool\)/)).toBeInTheDocument();
    expect(api.get).toHaveBeenCalledWith("/geography/routes/2/stops/");
    expect(screen.getByTestId("route-map-preview")).toBeInTheDocument();
  });
});
