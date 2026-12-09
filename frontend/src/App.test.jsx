import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import "@testing-library/jest-dom/vitest";
import App from "./App.jsx";
import api from "./services/api.js";

vi.mock("./services/api.js", () => ({
  default: {
    get: vi.fn(),
    post: vi.fn(),
    patch: vi.fn(),
    delete: vi.fn(),
  },
  apiOrigin: "http://127.0.0.1:8000",
  getErrorMessage: () => "Request failed",
}));

describe("BusTripAlert routes", () => {
  beforeEach(() => {
    vi.unstubAllEnvs();
    sessionStorage.clear();
    vi.clearAllMocks();
    vi.mocked(api.get).mockResolvedValue({ data: { results: [] } });
  });

  it("shows login without private navigation for an anonymous protected route", () => {
    render(<MemoryRouter initialEntries={["/bookings"]}><App /></MemoryRouter>);
    expect(screen.getByRole("heading", { name: "Customer Login" })).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "My bookings" })).not.toBeInTheDocument();
  });

  it("shows the public landing page without private navigation", () => {
    render(<MemoryRouter initialEntries={["/"]}><App /></MemoryRouter>);
    expect(screen.getByRole("heading", { name: "Never Miss Your Bus Again!" })).toBeInTheDocument();
    expect(screen.getByRole("navigation", { name: "Public navigation" })).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "My bookings" })).not.toBeInTheDocument();
  });

  it("redirects anonymous visitors from the customer dashboard to login", () => {
    render(<MemoryRouter initialEntries={["/customer/dashboard"]}><App /></MemoryRouter>);
    expect(screen.getByRole("heading", { name: "Customer Login" })).toBeInTheDocument();
    expect(screen.queryByText("CUSTOMER DASHBOARD")).not.toBeInTheDocument();
  });

  it("renders the customer login form", () => {
    render(<MemoryRouter initialEntries={["/login"]}><App /></MemoryRouter>);
    expect(screen.getByLabelText("Username")).toBeInTheDocument();
    expect(screen.getByLabelText("Password")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Customer Login" })).toBeInTheDocument();
  });

  it("uses the requested panel for its login title but redirects using the backend role", async () => {
    vi.mocked(api.post).mockResolvedValue({ data: { access: "access", refresh: "refresh" } });
    vi.mocked(api.get).mockResolvedValue({ data: { id: 1, username: "rider", role: "customer" } });
    render(<MemoryRouter initialEntries={["/login?role=admin"]}><App /></MemoryRouter>);
    expect(screen.getByRole("heading", { name: "Admin Login" })).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Username"), { target: { value: "rider" } });
    fireEvent.change(screen.getByLabelText("Password"), { target: { value: "SafePass!234" } });
    fireEvent.click(screen.getByRole("button", { name: "Log in" }));
    expect(await screen.findByRole("heading", { name: "Welcome" })).toBeInTheDocument();
    expect(screen.queryByText("Admin management APIs unavailable")).not.toBeInTheDocument();
  });

  it("keeps the internal demo login separate and redirects to its panel", async () => {
    vi.mocked(api.post).mockResolvedValue({ data: { access: "access", refresh: "refresh" } });
    vi.mocked(api.get).mockResolvedValue({ data: { id: 4, username: "bus_demo", role: "demo" } });
    render(<MemoryRouter initialEntries={["/internal/login"]}><App /></MemoryRouter>);
    expect(screen.getByRole("heading", { name: "Internal Demo Login" })).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Create an account" })).not.toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Username"), { target: { value: "bus_demo" } });
    fireEvent.change(screen.getByLabelText("Password"), { target: { value: "SafePass!234" } });
    fireEvent.click(screen.getByRole("button", { name: "Log in" }));
    expect(await screen.findByRole("heading", { name: "Internal Demo Control" })).toBeInTheDocument();
    expect(screen.queryByRole("navigation", { name: "Public navigation" })).not.toBeInTheDocument();
  });

  it("does not expose public registration when it is disabled", () => {
    render(<MemoryRouter initialEntries={["/register"]}><App /></MemoryRouter>);
    expect(screen.getByRole("heading", { name: "Registration is closed" })).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Get started" })).not.toBeInTheDocument();
  });

  it("does not trust cached user roles without a token", async () => {
    sessionStorage.setItem("user", JSON.stringify({ username: "operator", role: "operator" }));
    render(<MemoryRouter initialEntries={["/operator"]}><App /></MemoryRouter>);
    expect(await screen.findByRole("heading", { name: "Operator Login" })).toBeInTheDocument();
    expect(screen.queryByText("OPERATOR WORKSPACE")).not.toBeInTheDocument();
    expect(sessionStorage.getItem("user")).toBeNull();
  });

  it("verifies the backend role before rendering a protected dashboard after refresh", async () => {
    const customer = { id: 1, username: "rider", first_name: "Rider", role: "customer" };
    sessionStorage.setItem("accessToken", "test-access");
    sessionStorage.setItem("refreshToken", "test-refresh");
    sessionStorage.setItem("user", JSON.stringify({ username: "operator", role: "operator" }));
    let resolveProfile;
    vi.mocked(api.get).mockImplementation((url) => {
      if (url === "/auth/me/") return new Promise((resolve) => { resolveProfile = resolve; });
      return Promise.resolve({ data: { results: [] } });
    });

    render(<MemoryRouter initialEntries={["/operator"]}><App /></MemoryRouter>);
    expect(screen.getByText("Verifying your session…")).toBeInTheDocument();
    expect(screen.queryByText("OPERATOR WORKSPACE")).not.toBeInTheDocument();

    resolveProfile({ data: customer });
    expect(await screen.findByRole("heading", { name: "Welcome, Rider" })).toBeInTheDocument();
    await waitFor(() => expect(sessionStorage.getItem("user")).toContain('"role":"customer"'));
    expect(screen.queryByText("OPERATOR WORKSPACE")).not.toBeInTheDocument();
  });

  it("exposes a toggleable mobile navigation after session verification", async () => {
    sessionStorage.setItem("accessToken", "test-access");
    sessionStorage.setItem("refreshToken", "test-refresh");
    vi.mocked(api.get).mockImplementation((url) => Promise.resolve({
      data: url === "/auth/me/"
        ? { id: 1, username: "rider", first_name: "Rider", role: "customer" }
        : { results: [] },
    }));
    const { container } = render(<MemoryRouter initialEntries={["/customer/dashboard"]}><App /></MemoryRouter>);
    await screen.findByRole("heading", { name: "Welcome, Rider" });

    const menuButton = screen.getByRole("button", { name: "Open navigation", hidden: true });
    expect(container.querySelector("#mobile-navigation").hidden).toBe(true);
    fireEvent.click(menuButton);
    expect(menuButton).toHaveAttribute("aria-expanded", "true");
    expect(container.querySelector("#mobile-navigation").hidden).toBe(false);
  });

  it("provides text search when browser voice recognition is unavailable", async () => {
    sessionStorage.setItem("accessToken", "test-access");
    sessionStorage.setItem("refreshToken", "test-refresh");
    vi.mocked(api.get).mockImplementation((url) => Promise.resolve({
      data: url === "/auth/me/"
        ? { id: 1, username: "rider", role: "customer" }
        : { results: [] },
    }));
    render(<MemoryRouter initialEntries={["/customer/assistant"]}><App /></MemoryRouter>);
    expect(await screen.findByRole("heading", { name: "Voice journey assistant" })).toBeInTheDocument();
    expect(screen.getByText("Voice input is not supported in this browser; text search is available.")).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Bus, operator or route search"), { target: { value: "Hyderabad Warangal" } });
    fireEvent.click(screen.getByRole("button", { name: "Search" }));
    await waitFor(() => expect(api.get).toHaveBeenCalledWith("/journeys/", { params: { query: "Hyderabad Warangal" } }));
  });

  it("loads published route details only when a customer opens the route map", async () => {
    sessionStorage.setItem("accessToken", "test-access");
    sessionStorage.setItem("refreshToken", "test-refresh");
    vi.mocked(api.get).mockImplementation((url) => {
      if (url === "/auth/me/") {
        return Promise.resolve({ data: { id: 1, username: "rider", role: "customer" } });
      }
      if (url.startsWith("/journeys/")) {
        return Promise.resolve({ data: { results: [{
          id: 8,
          status: "scheduled",
          status_label: "Upcoming",
          source_name: "Origin",
          destination_name: "Destination",
          departure_time: "2031-02-20T08:05:00Z",
          provider_label: "Private operator",
          gps_status: "GPS_UNAVAILABLE",
          route_details: { id: 42, ordered_stops: [] },
          seat_availability_label: "No seat inventory",
          available_seats: [],
        }] } });
      }
      if (url === "/routes/42/") {
        return Promise.resolve({ data: { id: 42, name: "Published route", route_geometry: null, ordered_stops: [] } });
      }
      return Promise.resolve({ data: { results: [] } });
    });

    render(<MemoryRouter initialEntries={["/customer/search"]}><App /></MemoryRouter>);
    expect(await screen.findByText("Origin")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "View published route map" }));
    expect(await screen.findByText("No verified coordinates are available to map for this route.")).toBeInTheDocument();
    expect(api.get).toHaveBeenCalledWith("/routes/42/");
  });

  it("routes an authenticated operator to the operator dashboard", async () => {
    const operator = { id: 2, username: "operator", role: "operator" };
    vi.mocked(api.post).mockResolvedValue({ data: { access: "access", refresh: "refresh" } });
    vi.mocked(api.get).mockResolvedValue({ data: operator });
    render(<MemoryRouter initialEntries={["/login"]}><App /></MemoryRouter>);
    fireEvent.change(screen.getByLabelText("Username"), { target: { value: "operator" } });
    fireEvent.change(screen.getByLabelText("Password"), { target: { value: "SafePass!234" } });
    fireEvent.click(screen.getByRole("button", { name: "Log in" }));
    expect(await screen.findByRole("heading", { name: "Manage your journeys" })).toBeInTheDocument();
  });

  it("renders an owner-scoped operator tracking console", async () => {
    sessionStorage.setItem("accessToken", "test-access");
    sessionStorage.setItem("refreshToken", "test-refresh");
    vi.mocked(api.get).mockImplementation((url) => Promise.resolve({
      data: url === "/auth/me/"
        ? { id: 2, username: "operator", role: "operator" }
        : url === "/operator/journeys/"
          ? { results: [{ id: 42, journey_source: "private", source_name: "Hyderabad", destination_name: "Warangal", departure_time: "2026-12-10T09:00:00Z" }] }
          : { results: [] },
    }));
    render(<MemoryRouter initialEntries={["/operator/tracking"]}><App /></MemoryRouter>);
    expect(await screen.findByRole("heading", { name: "Journey tracking" })).toBeInTheDocument();
    expect(screen.getByText(/Submit operator-reported production GPS updates/)).toBeInTheDocument();
  });

  it("routes an authenticated administrator to the backend-backed admin dashboard", async () => {
    vi.mocked(api.post).mockResolvedValue({ data: { access: "access", refresh: "refresh" } });
    vi.mocked(api.get).mockImplementation((url) => Promise.resolve({
      data: url === "/auth/me/"
        ? { id: 4, username: "admin", role: "admin" }
        : { users: { total: 4 }, resources: {}, journeys: {}, bookings: {}, support: {} },
    }));
    render(<MemoryRouter initialEntries={["/login"]}><App /></MemoryRouter>);
    fireEvent.change(screen.getByLabelText("Username"), { target: { value: "admin" } });
    fireEvent.change(screen.getByLabelText("Password"), { target: { value: "SafePass!234" } });
    fireEvent.click(screen.getByRole("button", { name: "Log in" }));
    expect(await screen.findByRole("heading", { name: "Admin dashboard" })).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "My bookings" })).not.toBeInTheDocument();
  });

  it("revokes the refresh token and clears the local session on logout", async () => {
    vi.mocked(api.post)
      .mockResolvedValueOnce({ data: { access: "access", refresh: "refresh" } })
      .mockResolvedValueOnce({ data: {} });
    vi.mocked(api.get).mockResolvedValue({ data: { id: 2, username: "operator", role: "operator" } });
    render(<MemoryRouter initialEntries={["/login"]}><App /></MemoryRouter>);
    fireEvent.change(screen.getByLabelText("Username"), { target: { value: "operator" } });
    fireEvent.change(screen.getByLabelText("Password"), { target: { value: "SafePass!234" } });
    fireEvent.click(screen.getByRole("button", { name: "Log in" }));
    await screen.findByRole("heading", { name: "Manage your journeys" });
    fireEvent.click(screen.getByRole("button", { name: "Sign out" }));
    expect(await screen.findByRole("heading", { name: "Operator Login" })).toBeInTheDocument();
    expect(api.post).toHaveBeenLastCalledWith("/auth/logout/", { refresh: "refresh" });
    expect(sessionStorage.getItem("accessToken")).toBeNull();
    expect(sessionStorage.getItem("refreshToken")).toBeNull();
  });

  it("submits registration to the mounted authentication API route", async () => {
    vi.stubEnv("VITE_PUBLIC_REGISTRATION_ENABLED", "true");
    vi.mocked(api.post).mockResolvedValueOnce({ data: {} });
    render(<MemoryRouter initialEntries={["/register"]}><App /></MemoryRouter>);
    fireEvent.change(screen.getByLabelText("Full name"), { target: { value: "New Rider" } });
    fireEvent.change(screen.getByLabelText("Username"), { target: { value: "new-rider" } });
    fireEvent.change(screen.getByLabelText("Email"), { target: { value: "rider@example.com" } });
    fireEvent.change(screen.getByLabelText("Phone number with country code"), { target: { value: "+14155552671" } });
    fireEvent.change(screen.getByLabelText("Password"), { target: { value: "SafePass!234" } });
    fireEvent.change(screen.getByLabelText("Confirm password"), { target: { value: "SafePass!234" } });
    fireEvent.click(screen.getByRole("button", { name: "Create account" }));
    expect(await screen.findByRole("heading", { name: "Customer Login" })).toBeInTheDocument();
    expect(screen.getByRole("status")).toHaveTextContent("Your customer account was created.");
    expect(api.post).toHaveBeenCalledOnce();
    expect(api.post).toHaveBeenCalledWith("/auth/register/", expect.objectContaining({
      username: "new-rider",
      email: "rider@example.com",
      first_name: "New",
      last_name: "Rider",
      phone_number: "+14155552671",
    }));
  });

  it("shows customer registration from Customer Login and navigates to the form", () => {
    vi.stubEnv("VITE_PUBLIC_REGISTRATION_ENABLED", "true");
    render(<MemoryRouter initialEntries={["/login?role=customer"]}><App /></MemoryRouter>);
    fireEvent.click(screen.getByRole("link", { name: "Create an account" }));
    expect(screen.getByRole("heading", { name: "Create account" })).toBeInTheDocument();
  });

  it("rejects mismatched registration passwords without calling the API", () => {
    vi.stubEnv("VITE_PUBLIC_REGISTRATION_ENABLED", "true");
    render(<MemoryRouter initialEntries={["/register"]}><App /></MemoryRouter>);
    fireEvent.change(screen.getByLabelText("Full name"), { target: { value: "New Rider" } });
    fireEvent.change(screen.getByLabelText("Username"), { target: { value: "new-rider" } });
    fireEvent.change(screen.getByLabelText("Email"), { target: { value: "rider@example.com" } });
    fireEvent.change(screen.getByLabelText("Phone number with country code"), { target: { value: "+14155552671" } });
    fireEvent.change(screen.getByLabelText("Password"), { target: { value: "SafePass!234" } });
    fireEvent.change(screen.getByLabelText("Confirm password"), { target: { value: "Different!234" } });
    fireEvent.click(screen.getByRole("button", { name: "Show passwords" }));
    expect(screen.getByLabelText("Password")).toHaveAttribute("type", "text");
    expect(screen.getByLabelText("Confirm password")).toHaveAttribute("type", "text");
    fireEvent.click(screen.getByRole("button", { name: "Create account" }));
    expect(screen.getByRole("alert")).toHaveTextContent("Passwords do not match.");
    expect(api.post).not.toHaveBeenCalled();
  });

  it("renders a QR ticket only when the confirmed booking has a signed payload", async () => {
    sessionStorage.setItem("accessToken", "test-access");
    sessionStorage.setItem("refreshToken", "test-refresh");
    vi.mocked(api.get).mockImplementation((url) => {
      if (url === "/auth/me/") {
        return Promise.resolve({ data: { id: 1, username: "rider", role: "customer" } });
      }
      if (url === "/bookings/12/") {
        return Promise.resolve({ data: {
          id: 12,
          status: "confirmed",
          payment_status: "simulated",
          ticket_code: "12345678-1234-1234-1234-123456789012",
          ticket_qr_payload: "ticket-token.signature",
          journey_route: "Verified route",
          seat_number: "A1",
        } });
      }
      return Promise.resolve({ data: { results: [] } });
    });

    render(<MemoryRouter initialEntries={["/customer/bookings/12"]}><App /></MemoryRouter>);
    expect(await screen.findByRole("img", { name: "QR ticket" })).toBeInTheDocument();
    expect(screen.getByText(/QR image alone is not proof of a valid booking/)).toBeInTheDocument();
  });

  it("loads operator-owned bookings and submits scanned ticket payloads", async () => {
    sessionStorage.setItem("accessToken", "test-access");
    sessionStorage.setItem("refreshToken", "test-refresh");
    vi.mocked(api.get).mockImplementation((url) => {
      if (url === "/auth/me/") {
        return Promise.resolve({ data: { id: 2, username: "operator", role: "operator" } });
      }
      if (url === "/operator/bookings/") {
        return Promise.resolve({ data: { results: [{
          id: 21,
          customer_username: "rider",
          journey_route: "Verified route",
          seat_number: "A1",
          boarding_stop_name: "Start",
          destination_stop_name: "End",
          status: "confirmed",
        }] } });
      }
      return Promise.resolve({ data: { results: [] } });
    });
    vi.mocked(api.post).mockResolvedValue({ data: {
      valid: true,
      journey_route: "Verified route",
      seat_number: "A1",
    } });

    render(<MemoryRouter initialEntries={["/operator/bookings"]}><App /></MemoryRouter>);
    expect(await screen.findByText("Passenger rider")).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Scanned QR ticket payload"), { target: { value: "signed-payload" } });
    fireEvent.click(screen.getByRole("button", { name: "Validate ticket" }));
    expect(await screen.findByText(/Valid ticket · Verified route · Seat A1/)).toBeInTheDocument();
    expect(api.post).toHaveBeenCalledWith("/operator/tickets/validate/", { ticket_payload: "signed-payload" });
  });

  it("allows an operator to update an owned future journey schedule", async () => {
    sessionStorage.setItem("accessToken", "test-access");
    sessionStorage.setItem("refreshToken", "test-refresh");
    vi.mocked(api.get).mockImplementation((url) => {
      if (url === "/auth/me/") {
        return Promise.resolve({ data: { id: 2, username: "operator", role: "operator" } });
      }
      if (url === "/operator/journeys/7/") {
        return Promise.resolve({ data: {
          id: 7,
          status: "scheduled",
          status_label: "Upcoming",
          source_name: "Start",
          destination_name: "End",
          departure_time: "2030-01-01T10:00:00Z",
          arrival_time: null,
        } });
      }
      return Promise.resolve({ data: { results: [] } });
    });
    vi.mocked(api.patch).mockResolvedValue({ data: { status: "scheduled" } });

    render(<MemoryRouter initialEntries={["/operator/journeys/7"]}><App /></MemoryRouter>);
    expect(await screen.findByRole("heading", { name: "Journey details" })).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Departure"), { target: { value: "2030-01-02T10:00" } });
    fireEvent.click(screen.getByRole("button", { name: "Save schedule" }));
    expect(await screen.findByRole("status")).toHaveTextContent("Journey schedule updated.");
    expect(api.patch).toHaveBeenCalledWith("/operator/journeys/7/", expect.objectContaining({
      departure_time: expect.any(String),
      arrival_time: null,
    }));
  });

  it("allows an operator to manage bus capacity and seat inventory", async () => {
    sessionStorage.setItem("accessToken", "test-access");
    sessionStorage.setItem("refreshToken", "test-refresh");
    vi.mocked(api.get).mockImplementation((url) => {
      if (url === "/auth/me/") {
        return Promise.resolve({ data: { id: 2, username: "operator", role: "operator" } });
      }
      if (url === "/operator/buses/5/") {
        return Promise.resolve({ data: {
          id: 5,
          registration_number: "TS09AA1234",
          bus_name: "City Rider",
          fleet_name: "Metro",
          capacity: 1,
          seat_numbers: ["A1"],
          active: true,
        } });
      }
      return Promise.resolve({ data: { results: [] } });
    });
    vi.mocked(api.patch).mockResolvedValue({ data: {
      id: 5,
      registration_number: "TS09AA1234",
      bus_name: "City Rider",
      fleet_name: "Metro",
      capacity: 2,
      seat_numbers: ["A1", "A2"],
      active: true,
    } });

    render(<MemoryRouter initialEntries={["/operator/buses/5"]}><App /></MemoryRouter>);
    expect(await screen.findByRole("heading", { name: "Bus details" })).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Seat capacity"), { target: { value: "2" } });
    fireEvent.change(screen.getByLabelText("Seat identifiers, comma separated"), { target: { value: "A1, A2" } });
    fireEvent.click(screen.getByRole("button", { name: "Save bus details" }));
    expect(await screen.findByRole("status")).toHaveTextContent("Your bus details were updated.");
    expect(api.patch).toHaveBeenCalledWith("/operator/buses/5/", expect.objectContaining({
      capacity: 2,
      seat_numbers: ["A1", "A2"],
    }));
  });

  it("creates a private journey with its verified bus, route, and BusTripAlert seat layout", async () => {
    sessionStorage.setItem("accessToken", "test-access");
    sessionStorage.setItem("refreshToken", "test-refresh");
    vi.mocked(api.get).mockImplementation((url) => {
      if (url === "/auth/me/") {
        return Promise.resolve({ data: { id: 2, username: "operator", role: "operator" } });
      }
      if (url === "/operator/buses/") {
        return Promise.resolve({ data: { results: [{
          id: 5, registration_number: "TS09AA1234", bus_name: "City Rider",
          capacity: 2, seat_numbers: ["A1", "A2"], verified: true, active: true,
        }] } });
      }
      if (url === "/routes/?page_size=1000") {
        return Promise.resolve({ data: { results: [
          {
            id: 6, source_id: 1, destination_id: 2, source_name: "Start", destination_name: "End",
            ordered_stops: [{ sequence: 1, stop: { id: 1, name: "Start" } }, { sequence: 2, stop: { id: 2, name: "End" } }],
          },
          {
            id: 7, source_id: 2, destination_id: 1, source_name: "End", destination_name: "Start",
            ordered_stops: [{ sequence: 1, stop: { id: 2, name: "End" } }, { sequence: 2, stop: { id: 1, name: "Start" } }],
          },
        ] } });
      }
      if (url === "/stops/?page_size=1000") {
        return Promise.resolve({ data: { results: [
          { id: 1, name: "Start" },
          { id: 2, name: "End" },
        ] } });
      }
      return Promise.resolve({ data: { results: [] } });
    });
    vi.mocked(api.post).mockResolvedValue({ data: { id: 9 } });

    render(<MemoryRouter initialEntries={["/operator/journeys/new"]}><App /></MemoryRouter>);
    fireEvent.change(await screen.findByLabelText("Your active, verified bus"), { target: { value: "5" } });
    fireEvent.change(screen.getByLabelText("Verified source stop"), { target: { value: "1" } });
    fireEvent.change(screen.getByLabelText("Verified destination stop"), { target: { value: "2" } });
    const routeSelect = screen.getByLabelText("Matching verified route and ordered stops");
    expect(routeSelect.querySelectorAll("option")).toHaveLength(2);
    expect(screen.queryByRole("option", { name: "End → Start" })).not.toBeInTheDocument();
    fireEvent.change(routeSelect, { target: { value: "6" } });
    fireEvent.change(screen.getByLabelText("Journey date and departure"), { target: { value: "2030-01-02T10:00" } });
    fireEvent.click(screen.getByRole("button", { name: "Review and create private journey" }));

    expect(await screen.findByRole("status")).toHaveTextContent("Private BusTripAlert journey created.");
    expect(api.post).toHaveBeenCalledWith("/operator/journeys/", expect.objectContaining({
      bus: 5,
      route: 6,
      seat_capacity: 2,
      seat_numbers: ["A1", "A2"],
      departure_time: expect.any(String),
    }));
  });

  it("searches a verified RTC service and creates a separate BusTripAlert journey", async () => {
    sessionStorage.setItem("accessToken", "test-access");
    sessionStorage.setItem("refreshToken", "test-refresh");
    const service = {
      id: 18,
      provider: "APSRTC",
      source_type: "COMMUNITY",
      feed_source_name: "Reviewed community GTFS",
      source_notice: "Unofficial community data – not verified or endorsed by APSRTC.",
      license_name: "CC BY 4.0",
      license_url: "https://creativecommons.org/licenses/by/4.0/",
      feed_version: "test-feed",
      service_code: "APS-101",
      service_name: "City Express",
      route_name: "Origin to Destination",
      source_name: "Origin",
      destination_name: "Destination",
      stop_times: [
        { sequence: 1, stop_id: "S1", name: "Origin", departure_time: "08:05:00" },
        { sequence: 2, stop_id: "S2", name: "Destination", arrival_time: "12:00:00", departure_time: "12:00:00" },
      ],
      route_geometry: [],
      attribution: "Authorized source attribution",
      source_url: "https://example.test/apsrtc",
      live_gps_status: "LIVE_GPS_UNAVAILABLE",
    };
    vi.mocked(api.get).mockImplementation((url, config) => {
      if (url === "/auth/me/") {
        return Promise.resolve({ data: { id: 2, username: "operator", role: "operator" } });
      }
      if (url === "/operator/rtc-feed-status/") {
        return Promise.resolve({ data: {
          provider: config.params.provider,
          source_type: config.params.source_type,
          source_name: `${config.params.provider} official feed`,
          import_status: "READY",
          record_count: 1,
          verified_record_count: 1,
          last_successful_update: "2031-02-01T10:00:00Z",
          reason_for_failure: "",
          has_verified_services: true,
        } });
      }
      if (url === "/operator/rtc-services/") {
        return Promise.resolve({ data: { count: 1, next: null, previous: null, results: [service] } });
      }
      return Promise.resolve({ data: { results: [] } });
    });
    vi.mocked(api.post).mockResolvedValue({ data: { id: 19 } });

    render(<MemoryRouter initialEntries={["/operator/journeys/new"]}><App /></MemoryRouter>);
    expect(await screen.findByRole("heading", { name: "Create a BusTripAlert journey" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /Option B · APSRTC \/ TGSRTC/ }));
    await waitFor(() => expect(api.get).toHaveBeenCalledWith("/operator/rtc-services/", {
      params: { provider: "TGSRTC", source_type: "OFFICIAL", search: "", page: 1 },
    }));
    fireEvent.change(screen.getByLabelText("Transport corporation"), { target: { value: "APSRTC" } });
    await waitFor(() => expect(api.get).toHaveBeenCalledWith("/operator/rtc-services/", {
      params: { provider: "APSRTC", source_type: "OFFICIAL", search: "", page: 1 },
    }));
    fireEvent.change(screen.getByLabelText("APSRTC data source"), { target: { value: "COMMUNITY" } });
    await waitFor(() => expect(api.get).toHaveBeenCalledWith("/operator/rtc-services/", {
      params: { provider: "APSRTC", source_type: "COMMUNITY", search: "", page: 1 },
    }));
    expect(await screen.findByRole("button", { name: /APSRTC · APS-101/ })).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Service number, name, route, source or destination"), { target: { value: "APS-101" } });
    fireEvent.click(screen.getByRole("button", { name: "Search verified services" }));
    expect(await screen.findByRole("heading", { name: "2. Matching services" })).toBeInTheDocument();
    expect(screen.getAllByText("Unofficial community data – not verified or endorsed by APSRTC.").length).toBeGreaterThan(0);
    expect(screen.getByText("Route: Origin to Destination · 2 published stops")).toBeInTheDocument();
    expect(screen.getByText(/do not indicate live vehicle location or RTC seat availability/)).toBeInTheDocument();
    fireEvent.click(await screen.findByRole("button", { name: /APSRTC · APS-101/ }));
    expect(screen.getByText("CC BY 4.0")).toBeInTheDocument();
    expect(screen.getByText(/Reviewed community GTFS/)).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText("BusTripAlert journey date"), { target: { value: "2031-02-20" } });
    fireEvent.change(screen.getByLabelText("BusTripAlert seat capacity"), { target: { value: "2" } });
    fireEvent.change(screen.getByLabelText("BusTripAlert seat identifiers, comma separated"), { target: { value: "BTA-1, BTA-2" } });
    expect(screen.getByText(/BusTripAlert does not own this RTC bus/)).toHaveTextContent("LIVE_GPS_UNAVAILABLE");
    fireEvent.click(screen.getByRole("button", { name: "Create BusTripAlert journey" }));

    expect(await screen.findByRole("status")).toHaveTextContent("BusTripAlert journey created and linked to the selected RTC service.");
    expect(api.get).toHaveBeenCalledWith("/operator/rtc-services/", {
      params: { provider: "APSRTC", source_type: "COMMUNITY", search: "APS-101", page: 1 },
    });
    expect(api.post).toHaveBeenCalledWith("/operator/rtc-journeys/", expect.objectContaining({
      service: 18,
      journey_date: "2031-02-20",
      departure_time: "08:05",
      arrival_time: "12:00",
      seat_capacity: 2,
      seat_numbers: ["BTA-1", "BTA-2"],
    }));
  });

  it("paginates the provider listing without requiring a search term", async () => {
    sessionStorage.setItem("accessToken", "test-access");
    sessionStorage.setItem("refreshToken", "test-refresh");
    const service = {
      id: 21,
      provider: "TGSRTC",
      source_type: "OFFICIAL",
      feed_source_name: "TGSRTC official feed",
      source_notice: "",
      feed_version: "test-feed",
      service_code: "TGS-201",
      service_name: "Test RTC Service",
      route_name: "North to South",
      source_name: "North",
      destination_name: "South",
      stop_times: [],
      route_geometry: [],
      attribution: "Authorized source attribution",
      source_url: "https://example.test/tgsrtc",
      live_gps_status: "LIVE_GPS_UNAVAILABLE",
    };
    vi.mocked(api.get).mockImplementation((url, config) => {
      if (url === "/auth/me/") {
        return Promise.resolve({ data: { id: 2, username: "operator", role: "operator" } });
      }
      if (url === "/operator/rtc-feed-status/") {
        return Promise.resolve({ data: {
          provider: config.params.provider,
          source_type: config.params.source_type,
          source_name: `${config.params.provider} official feed`,
          import_status: "READY",
          record_count: 11,
          verified_record_count: 11,
          last_successful_update: "2031-02-01T10:00:00Z",
          reason_for_failure: "",
          has_verified_services: true,
        } });
      }
      if (url === "/operator/rtc-services/") {
        const secondPage = config.params.page === 2;
        return Promise.resolve({ data: {
          count: 11,
          next: secondPage ? null : "page=2",
          previous: secondPage ? "page=1" : null,
          results: [{ ...service, id: secondPage ? 22 : 21, service_code: secondPage ? "TGS-202" : "TGS-201" }],
        } });
      }
      return Promise.resolve({ data: { results: [] } });
    });

    render(<MemoryRouter initialEntries={["/operator/journeys/new"]}><App /></MemoryRouter>);
    fireEvent.click(await screen.findByRole("button", { name: /Option B · APSRTC \/ TGSRTC/ }));
    expect(await screen.findByRole("button", { name: /TGSRTC · TGS-201/ })).toBeInTheDocument();
    expect(api.get).toHaveBeenCalledWith("/operator/rtc-services/", {
      params: { provider: "TGSRTC", source_type: "OFFICIAL", search: "", page: 1 },
    });

    fireEvent.click(screen.getByRole("button", { name: "Next" }));
    expect(await screen.findByRole("button", { name: /TGSRTC · TGS-202/ })).toBeInTheDocument();
    expect(api.get).toHaveBeenCalledWith("/operator/rtc-services/", {
      params: { provider: "TGSRTC", source_type: "OFFICIAL", search: "", page: 2 },
    });
  });

  it("shows a retryable unavailable-dataset state instead of an empty-search message", async () => {
    sessionStorage.setItem("accessToken", "test-access");
    sessionStorage.setItem("refreshToken", "test-refresh");
    vi.mocked(api.get).mockImplementation((url, config) => {
      if (url === "/auth/me/") {
        return Promise.resolve({ data: { id: 2, username: "operator", role: "operator" } });
      }
      if (url === "/operator/rtc-feed-status/") {
        return Promise.resolve({ data: {
          provider: config.params.provider,
          source_type: config.params.source_type,
          source_name: `${config.params.provider} official source`,
          import_status: "UNAVAILABLE",
          record_count: 0,
          verified_record_count: 0,
          last_successful_update: null,
          reason_for_failure: "Official APSRTC dataset unavailable: no verified official feed is currently imported.",
          has_verified_services: false,
        } });
      }
      return Promise.resolve({ data: { results: [] } });
    });

    render(<MemoryRouter initialEntries={["/operator/journeys/new"]}><App /></MemoryRouter>);
    fireEvent.click(await screen.findByRole("button", { name: /Option B · APSRTC \/ TGSRTC/ }));
    fireEvent.change(screen.getByLabelText("Transport corporation"), { target: { value: "APSRTC" } });
    expect(await screen.findByText("Official APSRTC dataset unavailable.")).toBeInTheDocument();
    expect(screen.queryByText(/feed is available, but has no verified services/)).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Retry" }));
    await waitFor(() => expect(api.get).toHaveBeenCalledTimes(7));
    expect(api.get).toHaveBeenCalledWith("/operator/rtc-feed-status/", {
      params: { provider: "APSRTC", source_type: "OFFICIAL" },
    });
  });

  it("does not offer schedule edits for an RTC-linked journey", async () => {
    sessionStorage.setItem("accessToken", "test-access");
    sessionStorage.setItem("refreshToken", "test-refresh");
    vi.mocked(api.get).mockImplementation((url) => {
      if (url === "/auth/me/") {
        return Promise.resolve({ data: { id: 2, username: "operator", role: "operator" } });
      }
      if (url === "/operator/journeys/7/") {
        return Promise.resolve({ data: {
          id: 7,
          journey_source: "rtc",
          provider_label: "BusTripAlert journey linked to APSRTC service",
          rtc_provider: "APSRTC",
          rtc_service_code: "APS-101",
          rtc_source_url: "https://example.test/apsrtc",
          rtc_attribution: "Authorized source attribution",
          gps_status: "LIVE_GPS_UNAVAILABLE",
          seat_capacity: 2,
          source_name: "Origin",
          destination_name: "Destination",
          departure_time: "2031-02-20T08:05:00Z",
          status_label: "Upcoming",
          route_details: { ordered_stops: [] },
        } });
      }
      return Promise.resolve({ data: { results: [] } });
    });

    render(<MemoryRouter initialEntries={["/operator/journeys/7"]}><App /></MemoryRouter>);
    expect(await screen.findByText(/Official RTC route and schedule information cannot be changed here/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Save schedule" })).not.toBeInTheDocument();
  });

  it("creates an isolated demo session from the selected eligible bus and journey", async () => {
    sessionStorage.setItem("accessToken", "test-access");
    sessionStorage.setItem("refreshToken", "test-refresh");
    vi.mocked(api.get).mockImplementation((url) => {
      if (url === "/auth/me/") {
        return Promise.resolve({ data: { id: 4, username: "bus_demo", role: "demo" } });
      }
      if (url === "/internal/demo/buses/") {
        return Promise.resolve({ data: { results: [{ id: 8, registration_number: "TS 09 AB 1234" }], next: null, previous: null } });
      }
      if (url === "/internal/demo/buses/8/journeys/") {
        return Promise.resolve({ data: { results: [{
          id: 12,
          bus_number: "TS 09 AB 1234",
          departure_time: "2031-02-20T08:05:00Z",
          seat_capacity: 2,
          seat_numbers: ["A1", "A2"],
          route_details: {
            id: 2,
            name: "Verified Route",
            source_name: "Origin",
            destination_name: "Destination",
            ordered_stops: [
              { sequence: 1, stop: { id: 21, name: "Origin Stop" } },
              { sequence: 2, stop: { id: 22, name: "Intermediate Stop" } },
              { sequence: 3, stop: { id: 23, name: "Passenger Destination" } },
            ],
          },
        }] } });
      }
      return Promise.resolve({ data: { results: [] } });
    });
    vi.mocked(api.post).mockResolvedValue({ data: { id: 33 } });

    render(<MemoryRouter initialEntries={["/internal/demo-control"]}><App /></MemoryRouter>);
    expect(await screen.findByRole("heading", { name: "Internal Demo Control" })).toBeInTheDocument();
    expect(screen.getByLabelText("Simulation movement speed")).toHaveValue("1000");
    fireEvent.change(screen.getByLabelText("Eligible bus"), { target: { value: "8" } });
    fireEvent.change(await screen.findByLabelText("Journey for selected bus"), { target: { value: "12" } });
    fireEvent.change(screen.getByLabelText("Scenario name"), { target: { value: "Route rehearsal" } });
    fireEvent.click(screen.getByRole("button", { name: "Create isolated demo booking" }));

    await waitFor(() => expect(api.post).toHaveBeenCalledWith("/internal/demo/scenarios/", {
      name: "Route rehearsal",
      notes: "",
      bus: 8,
      journey: 12,
      boarding_stop: 21,
      destination_stop: 23,
    }));
    expect(screen.getByText(/Demo bookings, simulated GPS, alerts, and responses are stored separately/)).toBeInTheDocument();
  });

  it("explains an empty eligibility result and retries the backend check", async () => {
    sessionStorage.setItem("accessToken", "test-access");
    sessionStorage.setItem("refreshToken", "test-refresh");
    vi.mocked(api.get).mockImplementation((url) => {
      if (url === "/auth/me/") {
        return Promise.resolve({ data: { id: 4, username: "bus_demo", role: "demo" } });
      }
      if (url === "/internal/demo/eligibility/") {
        return Promise.resolve({ data: {
          message: "No eligible journeys are linked to the demo-enabled bus.",
          reasons: ["1 linked private journey is not explicitly demo-enabled.", "1 scheduled private journey has already departed."],
          counts: { eligible_buses: 0 },
          demo_customer_ready: true,
        } });
      }
      if (url === "/internal/demo/buses/") {
        return Promise.resolve({ data: { count: 0, results: [], next: null, previous: null } });
      }
      return Promise.resolve({ data: { results: [] } });
    });

    render(<MemoryRouter initialEntries={["/internal/demo-control"]}><App /></MemoryRouter>);
    expect(await screen.findByText(/not explicitly demo-enabled/)).toBeInTheDocument();
    expect(screen.getByText(/already departed/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Retry bus check" }));
    await waitFor(() => {
      expect(api.get).toHaveBeenCalledTimes(6);
      expect(api.get).toHaveBeenCalledWith("/internal/demo/eligibility/");
      expect(api.get).toHaveBeenCalledWith("/internal/demo/buses/", { params: { search: "", page: 1 } });
    });
  });

  it("shows a bus API error and retries the real endpoint", async () => {
    sessionStorage.setItem("accessToken", "test-access");
    sessionStorage.setItem("refreshToken", "test-refresh");
    vi.mocked(api.get).mockImplementation((url) => {
      if (url === "/auth/me/") {
        return Promise.resolve({ data: { id: 4, username: "bus_demo", role: "demo" } });
      }
      if (url === "/internal/demo/buses/" || url === "/internal/demo/eligibility/") {
        return Promise.reject(new Error("network unavailable"));
      }
      return Promise.resolve({ data: { results: [] } });
    });

    render(<MemoryRouter initialEntries={["/internal/demo-control"]}><App /></MemoryRouter>);
    expect(await screen.findByText("Could not load bus eligibility: Request failed")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Retry bus check" }));
    await waitFor(() => {
      expect(api.get).toHaveBeenCalledWith("/internal/demo/eligibility/");
      expect(api.get).toHaveBeenCalledWith("/internal/demo/buses/", { params: { search: "", page: 1 } });
    });
  });

  it("uses the backend pagination links to request the next bus page", async () => {
    sessionStorage.setItem("accessToken", "test-access");
    sessionStorage.setItem("refreshToken", "test-refresh");
    vi.mocked(api.get).mockImplementation((url, config) => {
      if (url === "/auth/me/") {
        return Promise.resolve({ data: { id: 4, username: "bus_demo", role: "demo" } });
      }
      if (url === "/internal/demo/eligibility/") {
        return Promise.resolve({ data: {
          message: "2 eligible buses and 2 eligible journeys available.",
          counts: { eligible_buses: 2 },
          reasons: [],
          demo_customer_ready: true,
        } });
      }
      if (url === "/internal/demo/buses/") {
        const page = config?.params?.page || 1;
        const bus = page === 1
          ? { id: 8, bus_number: "TS 09 AB 1234", registration_number: "TS 09 AB 1234" }
          : { id: 9, bus_number: "TS 09 XY 9876", registration_number: "TS 09 XY 9876" };
        return Promise.resolve({ data: {
          count: 2,
          results: [bus],
          next: page === 1 ? "?page=2" : null,
          previous: page === 2 ? "?page=1" : null,
        } });
      }
      return Promise.resolve({ data: { results: [] } });
    });

    render(<MemoryRouter initialEntries={["/internal/demo-control"]}><App /></MemoryRouter>);
    expect(await screen.findByRole("option", { name: /TS 09 AB 1234/ })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Next buses" }));
    expect(await screen.findByRole("option", { name: /TS 09 XY 9876/ })).toBeInTheDocument();
    expect(api.get).toHaveBeenCalledWith("/internal/demo/buses/", { params: { search: "", page: 2 } });
  });

  it("shows simulated journey tracking to the customer and posts responses only to the demo endpoint", async () => {
    sessionStorage.setItem("accessToken", "test-access");
    sessionStorage.setItem("refreshToken", "test-refresh");
    let simulatedCallStatus = "ringing";
    vi.mocked(api.get).mockImplementation((url) => {
      if (url === "/auth/me/") {
        return Promise.resolve({ data: { id: 1, username: "bus_customer", role: "customer" } });
      }
      if (url === "/customer/demo/bookings/") {
        return Promise.resolve({ data: { results: [{
          id: 19,
          status: "confirmed",
          alerts_paused: false,
          responses_allowed: true,
          boarding_stop_name: "Origin Stop",
          destination_stop_name: "Destination Stop",
          alert_events: [
            {
              id: 5,
              stage: "boarding:before:1",
              channel: "voice",
              status: "simulated",
              content: "Your boarding point is one stop ahead.",
              created_at: "2031-02-20T08:05:00Z",
              call: {
                id: 55,
                status: simulatedCallStatus,
                voice_language: "te-IN",
                started_at: "2031-02-20T08:05:00Z",
              },
            },
            {
              id: 6,
              stage: "boarding:before:1",
              channel: "sms",
              status: "simulated",
              content: "Your boarding point is one stop ahead.",
              created_at: "2031-02-20T08:05:00Z",
            },
          ],
          support_request: {
            id: 90,
            status: "open",
            description: "Passenger requested demo human support.",
            created_at: "2031-02-20T08:05:00Z",
          },
          passenger_responses: [],
          latest_gps: { latitude: "17.000000", longitude: "78.000000", recorded_at: "2031-02-20T08:05:00Z" },
          scenario: {
            id: 33,
            status: "running",
            source_label: "Origin",
            destination_label: "Destination",
            bus_number: "TS 09 AB 1234",
            started_at: "2031-02-20T08:05:00Z",
            route_progress_percent: 25,
            current_stop_index: 0,
            target_stop_index: 1,
            lifecycle_events: [{
              id: 70,
              event_type: "bus_started",
              description: "Demo bus simulation started.",
              status: "simulated",
              created_at: "2031-02-20T08:05:00Z",
            }],
            route_details: {
              id: 2,
              name: "Verified Route",
              route_geometry: null,
              ordered_stops: [],
            },
          },
        }] } });
      }
      return Promise.resolve({ data: { results: [] } });
    });
    vi.mocked(api.post).mockImplementation((url, payload) => {
      if (url.includes("/calls/")) {
        simulatedCallStatus = {
          answer: "connected",
          play_message: "message_playing",
          complete: "completed",
        }[payload.action] || "ringing";
        return Promise.resolve({
          data: { id: 55, status: simulatedCallStatus, voice_language: "te-IN" },
        });
      }
      return Promise.resolve({ data: { message: "Demo response recorded." } });
    });

    render(<MemoryRouter initialEntries={["/customer/tracking"]}><App /></MemoryRouter>);
    expect(await screen.findByRole("heading", { name: "Demo journey tracking" })).toBeInTheDocument();
    expect(screen.getByText(/SIMULATED — INTERNAL DEMO ONLY/)).toBeInTheDocument();
    expect(screen.getByText(/Passenger boarding: Origin Stop · Passenger destination: Destination Stop/)).toBeInTheDocument();
    expect(screen.getByText(/SIMULATED INCOMING CALL · RINGING/)).toBeInTheDocument();
    expect(screen.getByText(/SIMULATED SMS/)).toBeInTheDocument();
    expect(screen.getByText(/SIMULATED SUPPORT REQUEST · OPEN/)).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Demo session lifecycle" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Answer simulated call" }));
    await waitFor(() => expect(api.post).toHaveBeenCalledWith(
      "/customer/demo/bookings/19/calls/55/",
      { action: "answer" },
    ));
    fireEvent.click(await screen.findByRole("button", { name: "Play voice message" }));
    await waitFor(() => expect(api.post).toHaveBeenCalledWith(
      "/customer/demo/bookings/19/calls/55/",
      { action: "play_message" },
    ));
    fireEvent.click(await screen.findByRole("button", { name: "Mark call complete" }));
    await waitFor(() => expect(api.post).toHaveBeenCalledWith(
      "/customer/demo/bookings/19/calls/55/",
      { action: "complete" },
    ));
    fireEvent.click(screen.getByRole("button", { name: "I am on the demo bus" }));
    await waitFor(() => expect(api.post).toHaveBeenCalledWith(
      "/customer/demo/bookings/19/responses/",
      { action: "on_bus" },
    ));
    expect(api.post).not.toHaveBeenCalledWith("/tracking/updates/", expect.anything());
  });
});
