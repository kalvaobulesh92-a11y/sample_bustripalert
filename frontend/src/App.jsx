import { lazy, Suspense, useEffect, useRef, useState } from "react";
import { Link, Navigate, Route, Routes, useLocation, useNavigate, useParams } from "react-router-dom";
import { ArrowRight, Bell, BusFront, CalendarDays, Clock3, MapPin, Menu, Search, ShieldCheck, X } from "lucide-react";
import { QRCodeSVG } from "qrcode.react";
import api, { getErrorMessage } from "./services/api.js";
import {
  AboutPage,
  ContactPage,
  HomePage,
  HowItWorksPage,
  PolicyPage,
  PublicFooter,
  PublicHeader,
  UnavailablePage,
} from "./pages/PublicPages.jsx";

const RouteMap = lazy(() => import("./RouteMap.jsx"));

const customerNavigation = [
  ["Dashboard", "/customer/dashboard"],
  ["Search buses", "/customer/search"],
  ["My bookings", "/customer/bookings"],
  ["Active journey", "/customer/active-journey"],
  ["Tracking", "/customer/tracking"],
  ["Assistant", "/customer/assistant"],
  ["Notifications", "/customer/notifications"],
  ["Support", "/customer/support"],
  ["Profile", "/customer/profile"],
];

function dashboardPath(user) {
  if (user?.role === "customer") return "/customer/dashboard";
  if (user?.role === "operator") return "/operator/dashboard";
  if (user?.role === "admin") return "/admin/dashboard";
  if (user?.role === "demo") return "/internal/demo-control";
  return "/login";
}

function clearStoredAuth() {
  sessionStorage.removeItem("accessToken");
  sessionStorage.removeItem("refreshToken");
  sessionStorage.removeItem("user");
}

function App() {
  const [user, setUser] = useState(null);
  const [authLoading, setAuthLoading] = useState(() => Boolean(sessionStorage.getItem("accessToken")));
  const [authError, setAuthError] = useState("");
  const [mobileNavigationOpen, setMobileNavigationOpen] = useState(false);
  const location = useLocation();
  const navigation = user?.role === "operator"
    ? [["Dashboard", "/operator/dashboard"], ["Buses", "/operator/buses"], ["Journeys", "/operator/journeys"], ["Bookings", "/operator/bookings"], ["Tracking", "/operator/tracking"], ["Profile", "/operator/profile"]]
    : user?.role === "admin"
      ? [["Admin dashboard", "/admin/dashboard"]]
      : user?.role === "demo"
        ? [["Demo control", "/internal/demo-control"]]
        : customerNavigation;

  useEffect(() => {
    setMobileNavigationOpen(false);
  }, [location.pathname]);

  useEffect(() => {
    let active = true;
    if (!sessionStorage.getItem("accessToken")) {
      clearStoredAuth();
      setAuthLoading(false);
    } else {
      api.get("/auth/me/")
        .then(({ data }) => {
          if (!active) return;
          sessionStorage.setItem("user", JSON.stringify(data));
          setUser(data);
          setAuthError("");
        })
        .catch((error) => {
          if (!active) return;
          setUser(null);
          setAuthError(getErrorMessage(error));
        })
        .finally(() => {
          if (active) setAuthLoading(false);
        });
    }
    function handleExpiredSession() {
      clearStoredAuth();
      setUser(null);
      setAuthLoading(false);
    }
    window.addEventListener("auth:expired", handleExpiredSession);
    return () => {
      active = false;
      window.removeEventListener("auth:expired", handleExpiredSession);
    };
  }, []);

  function finishLogin(profile) {
    setUser(profile);
    setAuthError("");
  }

  async function signOut() {
    let logoutError = "";
    const refresh = sessionStorage.getItem("refreshToken");
    if (refresh && sessionStorage.getItem("accessToken")) {
      try {
        await api.post("/auth/logout/", { refresh });
      } catch (error) {
        logoutError = `Signed out on this device, but server token revocation failed: ${getErrorMessage(error)}`;
      }
    }
    clearStoredAuth();
    setUser(null);
    setAuthError(logoutError);
  }

  return (
    <div className={`app-shell ${!user && !authLoading ? "public-shell" : ""}`}>
      {user && <aside className="sidebar">
        <Link className="brand" to="/" aria-label="BusTripAlert home">
          <span className="brand-mark"><BusFront size={22} /></span>
          <span><strong>BusTripAlert</strong><small>Never miss your bus</small></span>
        </Link>
        <p className="nav-caption">{user?.role === "operator" ? "OPERATOR" : user?.role === "admin" ? "ADMINISTRATION" : user?.role === "demo" ? "INTERNAL DEMO" : "JOURNEY"}</p>
        <nav aria-label="Main navigation">
          {navigation.map(([label, path]) => (
            <Link key={path} to={path} className={`nav-link ${location.pathname === path ? "active" : ""}`}>
              {label}
            </Link>
          ))}
        </nav>
        <div className="sidebar-note">
          <ShieldCheck size={18} />
          <p>Journey details are shown only when verified information is available.</p>
        </div>
        {user && <button className="text-button signout" onClick={signOut}>Sign out</button>}
      </aside>}
      {!user && !authLoading && <PublicHeader />}
      <main className="main-panel">
        {user && <header className="topbar">
          <div className="mobile-brand"><BusFront size={19} /> BusTripAlert</div>
          <button
            className="mobile-menu-button"
            type="button"
            aria-label={mobileNavigationOpen ? "Close navigation" : "Open navigation"}
            aria-expanded={mobileNavigationOpen}
            aria-controls="mobile-navigation"
            onClick={() => setMobileNavigationOpen((open) => !open)}
          >
            {mobileNavigationOpen ? <X size={20} /> : <Menu size={20} />}
          </button>
          <span className="topbar-spacer" />
          {user?.role === "customer" && <Link className="icon-button" to="/notifications" aria-label="Notifications"><Bell size={19} /></Link>}
          <span className="user-chip">{user.first_name || user.username}</span>
        </header>}
        {user && <nav
          id="mobile-navigation"
          className="mobile-navigation"
          aria-label="Mobile navigation"
          hidden={!mobileNavigationOpen}
        >
          {navigation.map(([label, path]) => <Link key={path} to={path} className="nav-link">{label}</Link>)}
          <button className="text-button signout" onClick={signOut}>Sign out</button>
        </nav>}
        {authError && <p className="alert error" role="alert">{authError}</p>}
        {authLoading ? <section className="content" role="status">Verifying your session…</section> : (
          <Routes>
            <Route path="/" element={user ? <Navigate to={dashboardPath(user)} replace /> : <HomePage />} />
            <Route path="/about" element={<AboutPage />} />
            <Route path="/how-it-works" element={<HowItWorksPage />} />
            <Route path="/contact" element={<ContactPage />} />
            <Route path="/privacy" element={<PolicyPage kind="privacy" />} />
            <Route path="/terms" element={<PolicyPage kind="terms" />} />
            <Route path="/search" element={user?.role === "demo" ? <Navigate to="/internal/demo-control" replace /> : <JourneyDashboard user={user} searchOnly />} />
            <Route path="/customer/search" element={<Protected user={user} requiredRole="customer"><JourneyDashboard user={user} searchOnly /></Protected>} />
            <Route path="/login" element={user ? <Navigate to={dashboardPath(user)} replace /> : <Login onLogin={finishLogin} />} />
            <Route path="/internal/login" element={user ? <Navigate to={dashboardPath(user)} replace /> : <Login panelRole="demo" onLogin={finishLogin} />} />
            <Route path="/register" element={user ? <Navigate to={dashboardPath(user)} replace /> : import.meta.env.VITE_PUBLIC_REGISTRATION_ENABLED === "true" ? <Register onLogin={finishLogin} /> : <RegistrationClosed />} />
            <Route path="/customer" element={<Protected user={user} requiredRole="customer"><Navigate to="/customer/dashboard" replace /></Protected>} />
            <Route path="/customer/dashboard" element={<Protected user={user} requiredRole="customer"><CustomerDashboard user={user} /></Protected>} />
            <Route path="/dashboard" element={<Navigate to="/customer/dashboard" replace />} />
            <Route path="/customer/bookings/:bookingId" element={<Protected user={user} requiredRole="customer"><BookingDetailPage /></Protected>} />
            <Route path="/customer/bookings" element={<Protected user={user} requiredRole="customer"><BookingsPage /></Protected>} />
            <Route path="/bookings" element={<Protected user={user} requiredRole="customer"><BookingsPage /></Protected>} />
            <Route path="/customer/active-journey" element={<Protected user={user} requiredRole="customer"><ActiveJourneyPage /></Protected>} />
            <Route path="/journey" element={<Protected user={user} requiredRole="customer"><ActiveJourneyPage /></Protected>} />
            <Route path="/customer/tracking" element={<Protected user={user} requiredRole="customer"><ActiveJourneyPage /></Protected>} />
            <Route path="/customer/assistant" element={<Protected user={user} requiredRole="customer"><CustomerAssistantPage user={user} /></Protected>} />
            <Route path="/customer/notifications" element={<Protected user={user} requiredRole="customer"><AlertHistory /></Protected>} />
            <Route path="/notifications" element={<Protected user={user} requiredRole="customer"><AlertHistory /></Protected>} />
            <Route path="/customer/support" element={<Protected user={user} requiredRole="customer"><SupportPage /></Protected>} />
            <Route path="/support" element={<Protected user={user} requiredRole="customer"><SupportPage /></Protected>} />
            <Route path="/customer/profile" element={<Protected user={user} requiredRole="customer"><ProfilePage onUpdate={finishLogin} /></Protected>} />
            <Route path="/profile" element={<Protected user={user} requiredRole="customer"><ProfilePage onUpdate={finishLogin} /></Protected>} />
            <Route path="/operator/dashboard" element={<Protected user={user} requiredRole="operator"><OperatorDashboard /></Protected>} />
            <Route path="/operator" element={<Navigate to="/operator/dashboard" replace />} />
            <Route path="/operator/buses/new" element={<Protected user={user} requiredRole="operator"><OperatorDashboard /></Protected>} />
            <Route path="/operator/buses/:busId" element={<Protected user={user} requiredRole="operator"><OperatorBusDetailPage /></Protected>} />
            <Route path="/operator/buses" element={<Protected user={user} requiredRole="operator"><OperatorDashboard /></Protected>} />
            <Route path="/operator/journeys/new" element={<Protected user={user} requiredRole="operator"><OperatorJourneyCreatePage /></Protected>} />
            <Route path="/operator/journeys/:journeyId" element={<Protected user={user} requiredRole="operator"><OperatorJourneyDetailPage /></Protected>} />
            <Route path="/operator/journeys" element={<Protected user={user} requiredRole="operator"><OperatorDashboard /></Protected>} />
            <Route path="/operator/tracking" element={<Protected user={user} requiredRole="operator"><OperatorTrackingPage /></Protected>} />
            <Route path="/operator/bookings" element={<Protected user={user} requiredRole="operator"><OperatorBookingsPage /></Protected>} />
            <Route path="/operator/profile" element={<Protected user={user} requiredRole="operator"><ProfilePage onUpdate={finishLogin} /></Protected>} />
            <Route path="/admin" element={<Protected user={user} requiredRole="admin"><Navigate to="/admin/dashboard" replace /></Protected>} />
            <Route path="/admin/dashboard" element={<Protected user={user} requiredRole="admin"><AdminDashboard /></Protected>} />
            <Route path="/admin/*" element={<Protected user={user} requiredRole="admin"><Navigate to="/admin/dashboard" replace /></Protected>} />
            <Route path="/internal/demo-control" element={<Protected user={user} requiredRole="demo"><DemoControlPage /></Protected>} />
            <Route path="/internal/*" element={<Protected user={user} requiredRole="demo"><SimplePage title="Page not found" text="That internal demo page does not exist." /></Protected>} />
            <Route path="/customer/*" element={<Protected user={user} requiredRole="customer"><SimplePage title="Page not found" text="That customer page does not exist." /></Protected>} />
            <Route path="/operator/*" element={<Protected user={user} requiredRole="operator"><SimplePage title="Page not found" text="That operator page does not exist." /></Protected>} />
            <Route path="*" element={<SimplePage title="Page not found" text="That page does not exist." />} />
          </Routes>
        )}
      </main>
      {!user && !authLoading && <PublicFooter />}
    </div>
  );
}

function Protected({ user, requiredRole, children }) {
  if (!user) return <Navigate to={requiredRole === "demo" ? "/internal/login" : `/login?role=${requiredRole || "customer"}`} replace />;
  if (requiredRole && user.role !== requiredRole) return <Navigate to={dashboardPath(user)} replace />;
  return children;
}

function AdminDashboard() {
  const [dashboard, setDashboard] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    api.get("/admin/dashboard/")
      .then(({ data }) => { if (active) setDashboard(data); })
      .catch((requestError) => { if (active) setError(getErrorMessage(requestError)); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, []);

  const apiOrigin = new URL(import.meta.env.VITE_API_BASE_URL || "/api/v1", window.location.origin);
  const djangoAdminUrl = new URL("/admin/", apiOrigin.origin).toString();
  const metrics = [
    ["Users", dashboard?.users?.total],
    ["Buses awaiting verification", dashboard?.resources?.buses_pending_verification],
    ["Routes awaiting verification", dashboard?.resources?.routes_pending_verification],
    ["RTC services awaiting review", dashboard?.resources?.rtc_services_pending_review],
    ["Open support requests", dashboard?.support?.open],
    ["Confirmed bookings", dashboard?.bookings?.confirmed],
  ];

  return <section className="content">
    <p className="eyebrow">ADMINISTRATION</p>
    <h1>Admin dashboard</h1>
    <p className="muted">Operational counts from the backend. Review and management actions remain in the permission-controlled Django Admin.</p>
    {error && <div className="alert error" role="alert">{error}</div>}
    {loading ? <div className="journey-card skeleton" role="status">Loading administration summary…</div> : <div className="operator-grid admin-metrics">
      {metrics.map(([label, count]) => <article className="journey-card" key={label}>
        <p className="eyebrow">{label}</p><strong className="admin-metric-value">{count ?? "—"}</strong>
      </article>)}
    </div>}
    <article className="journey-card admin-console-card">
      <h2>Review and manage records</h2>
      <p className="muted">Verify fleet and route records, review RTC feed provenance, handle support requests, and manage accounts using staff-authorized Django Admin.</p>
      <a className="button button-outline" href={djangoAdminUrl} target="_blank" rel="noreferrer">Open Django Admin</a>
    </article>
    <p className="data-note">This summary is read-only. Demo accounts have no access to production records or these management tools.</p>
  </section>;
}

function CustomerAssistantPage({ user }) {
  const [query, setQuery] = useState("");
  const [journeys, setJourneys] = useState([]);
  const [loading, setLoading] = useState(false);
  const [listening, setListening] = useState(false);
  const [error, setError] = useState("");
  const [feedback, setFeedback] = useState("");
  const recognitionRef = useRef(null);
  const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  const speechSynthesisAvailable = Boolean(window.speechSynthesis && window.SpeechSynthesisUtterance);

  useEffect(() => () => {
    recognitionRef.current?.abort();
    window.speechSynthesis?.cancel();
  }, []);

  function startVoiceSearch() {
    if (!Recognition) {
      setFeedback("Voice input is not supported in this browser. Type your search phrase instead.");
      return;
    }
    setError("");
    setFeedback("Listening. Your browser may ask for microphone permission.");
    const recognition = new Recognition();
    recognition.lang = user.preferred_voice_language || "en-IN";
    recognition.maxAlternatives = 1;
    recognition.onresult = (event) => {
      const transcript = event.results?.[0]?.[0]?.transcript?.trim();
      if (!transcript) {
        setError("No speech was recognized. Try again or type your search.");
        return;
      }
      setQuery(transcript);
      setFeedback("Speech transcribed. Review the text and choose Search before sending it.");
    };
    recognition.onerror = (event) => {
      setError(`Voice input could not be completed${event.error ? ` (${event.error})` : ""}. Type your search instead.`);
      setFeedback("");
    };
    recognition.onend = () => setListening(false);
    recognitionRef.current = recognition;
    setListening(true);
    try {
      recognition.start();
    } catch (recognitionError) {
      setListening(false);
      setError(`Voice input could not start: ${recognitionError.message}`);
      setFeedback("");
    }
  }

  async function searchJourneys(event) {
    event.preventDefault();
    const trimmedQuery = query.trim();
    if (!trimmedQuery) return;
    setLoading(true);
    setError("");
    setFeedback("");
    try {
      const { data } = await api.get("/journeys/", { params: { query: trimmedQuery } });
      setJourneys(data.results || []);
    } catch (requestError) {
      setError(getErrorMessage(requestError));
      setJourneys([]);
    } finally {
      setLoading(false);
    }
  }

  function speakResults() {
    if (!speechSynthesisAvailable) {
      setFeedback("Spoken results are not supported in this browser. The journey details are available as text.");
      return;
    }
    const first = journeys[0];
    const summary = first
      ? `${journeys.length} matching journey${journeys.length === 1 ? "" : "s"}. First result: ${first.source_name} to ${first.destination_name}, departing ${new Date(first.departure_time).toLocaleString()}.`
      : `No matching journeys were found for ${query}.`;
    const utterance = new window.SpeechSynthesisUtterance(summary);
    utterance.lang = user.preferred_voice_language || "en-IN";
    window.speechSynthesis.cancel();
    window.speechSynthesis.speak(utterance);
  }

  return <section className="content">
    <p className="eyebrow">CUSTOMER ACCESSIBILITY</p>
    <h1>Voice journey assistant</h1>
    <p className="muted">Use your browser's speech recognition to enter a search phrase, then review the text before searching verified journey listings. This is not AI travel advice.</p>
    <p className="data-note">Microphone access starts only after you choose voice input. Browser speech services may process audio outside BusTripAlert; the transcript is sent to the journey search API only after you choose Search.</p>
    <form className="auth-card support-form" onSubmit={searchJourneys}>
      <label className="field"><span>Bus, operator or route search</span><input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="For example, Hyderabad to Warangal" /></label>
      <div className="booking-actions">
        <button className="button button-outline" type="button" onClick={startVoiceSearch} disabled={listening}>
          {listening ? "Listening…" : "Use voice input"}
        </button>
        <button className="button button-primary" type="submit" disabled={loading || !query.trim()}>
          {loading ? "Searching…" : "Search"}
        </button>
      </div>
      <p className="data-note" role="status">{feedback || (Recognition ? "Voice input is available when supported and microphone permission is granted." : "Voice input is not supported in this browser; text search is available.")}</p>
      {error && <p className="alert error" role="alert">{error}</p>}
    </form>
    <div className="section-heading">
      <div><p className="eyebrow">VERIFIED LISTINGS</p><h2>Search results</h2></div>
      {speechSynthesisAvailable && journeys.length > 0 && <button className="text-button" onClick={speakResults}>Read results aloud</button>}
    </div>
    {journeys.length
      ? <div className="journey-list">{journeys.map((journey) => <JourneyCard key={journey.id} journey={journey} user={user} />)}</div>
      : !loading && <div className="empty-state"><p>{query ? "No matching verified journeys found." : "Enter or speak a search phrase to find verified journeys."}</p></div>}
  </section>;
}

function DemoControlPage() {
  const [scenarios, setScenarios] = useState([]);
  const [buses, setBuses] = useState({ results: [], next: null, previous: null });
  const [busSearch, setBusSearch] = useState("");
  const [busPage, setBusPage] = useState(1);
  const [selectedBus, setSelectedBus] = useState("");
  const [journeys, setJourneys] = useState([]);
  const [selectedJourney, setSelectedJourney] = useState("");
  const [boardingStopId, setBoardingStopId] = useState("");
  const [passengerDestinationStopId, setPassengerDestinationStopId] = useState("");
  const [form, setForm] = useState({ name: "", notes: "" });
  const [loading, setLoading] = useState(true);
  const [busesLoading, setBusesLoading] = useState(true);
  const [eligibilityLoading, setEligibilityLoading] = useState(true);
  const [journeysLoading, setJourneysLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [busyScenario, setBusyScenario] = useState(null);
  const [error, setError] = useState("");
  const [busError, setBusError] = useState("");
  const [journeyError, setJourneyError] = useState("");
  const [message, setMessage] = useState("");
  const [refresh, setRefresh] = useState(0);
  const [busRetry, setBusRetry] = useState(0);
  const [journeyRetry, setJourneyRetry] = useState(0);
  const [eligibility, setEligibility] = useState(null);
  const [simulationIntervalMs, setSimulationIntervalMs] = useState(1000);
  const [selectedScenarioId, setSelectedScenarioId] = useState(null);

  useEffect(() => {
    let active = true;
    api.get("/internal/demo/scenarios/")
      .then(({ data }) => { if (active) setScenarios(data.results || []); })
      .catch((requestError) => { if (active) setError(getErrorMessage(requestError)); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [refresh]);

  useEffect(() => {
    const isAdvancing = scenarios.some((scenario) => (
      scenario.status === "running" && scenario.current_stop_index !== scenario.target_stop_index
    ));
    if (isAdvancing) return undefined;
    let active = true;
    const timer = window.setInterval(() => {
      api.get("/internal/demo/scenarios/")
        .then(({ data }) => { if (active) setScenarios(data.results || []); })
        .catch((requestError) => { if (active) setError(getErrorMessage(requestError)); });
    }, 5000);
    return () => { active = false; window.clearInterval(timer); };
  }, [scenarios]);

  useEffect(() => {
    let active = true;
    setBusesLoading(true);
    setBusError("");
    api.get("/internal/demo/buses/", { params: { search: busSearch, page: busPage } })
      .then(({ data }) => { if (active) setBuses(data); })
      .catch((requestError) => {
        if (active) {
          setBuses({ results: [], next: null, previous: null });
          setBusError(getErrorMessage(requestError));
        }
      })
      .finally(() => { if (active) setBusesLoading(false); });
    return () => { active = false; };
  }, [busSearch, busPage, busRetry]);

  useEffect(() => {
    let active = true;
    setEligibilityLoading(true);
    api.get("/internal/demo/eligibility/")
      .then(({ data }) => { if (active) setEligibility(data); })
      .catch((requestError) => { if (active) setBusError(getErrorMessage(requestError)); })
      .finally(() => { if (active) setEligibilityLoading(false); });
    return () => { active = false; };
  }, [busRetry]);

  useEffect(() => {
    if (!selectedBus) {
      setJourneys([]);
      setSelectedJourney("");
      setJourneyError("");
      return undefined;
    }
    let active = true;
    setJourneysLoading(true);
    setJourneyError("");
    setSelectedJourney("");
    api.get(`/internal/demo/buses/${selectedBus}/journeys/`)
      .then(({ data }) => { if (active) setJourneys(data.results || []); })
      .catch((requestError) => {
        if (active) {
          setJourneys([]);
          setJourneyError(getErrorMessage(requestError));
        }
      })
      .finally(() => { if (active) setJourneysLoading(false); });
    return () => { active = false; };
  }, [selectedBus, journeyRetry]);

  useEffect(() => {
    const moving = scenarios.filter((scenario) => (
      scenario.status === "running" && scenario.current_stop_index !== scenario.target_stop_index
    ));
    if (!moving.length) return undefined;
    let active = true;
    let advancing = false;
    const timer = window.setInterval(async () => {
      if (advancing) return;
      advancing = true;
      try {
        const updates = await Promise.all(moving.map(async (scenario) => {
          const { data } = await api.post(`/internal/demo/scenarios/${scenario.id}/control/`, { action: "advance" });
          return data;
        }));
        if (active) setScenarios((current) => current.map((scenario) => (
          updates.find((update) => update.id === scenario.id) || scenario
        )));
      } catch (requestError) {
        if (active) setError(getErrorMessage(requestError));
      } finally {
        advancing = false;
      }
    }, simulationIntervalMs);
    return () => { active = false; window.clearInterval(timer); };
  }, [scenarios, simulationIntervalMs]);

  async function createScenario(event) {
    event.preventDefault();
    setSaving(true);
    setError("");
    setMessage("");
    try {
      const { data } = await api.post("/internal/demo/scenarios/", {
        ...form,
        bus: Number(selectedBus),
        journey: Number(selectedJourney),
        boarding_stop: Number(boardingStopId),
        destination_stop: Number(passengerDestinationStopId),
      });
      setForm({ name: "", notes: "" });
      setMessage("Isolated demo booking created for the selected BusTripAlert journey.");
      setSelectedScenarioId(data.id);
      setRefresh((value) => value + 1);
    } catch (requestError) {
      setError(getErrorMessage(requestError));
    } finally {
      setSaving(false);
    }
  }

  async function controlScenario(id, action) {
    if (["end", "cancel"].includes(action) && !window.confirm(
      action === "cancel"
        ? "Cancel this demo simulation? Its history will remain available."
        : "End this demo simulation? Its history will remain available.",
    )) return;
    setBusyScenario(id);
    setError("");
    setMessage("");
    try {
      const { data } = await api.post(`/internal/demo/scenarios/${id}/control/`, { action });
      setScenarios((current) => current.map((scenario) => scenario.id === id ? data : scenario));
      setMessage(`Demo scenario ${action.replaceAll("_", " ")} completed.`);
    } catch (requestError) {
      setError(getErrorMessage(requestError));
    } finally {
      setBusyScenario(null);
    }
  }

  async function deleteScenario(id) {
    setError("");
    setMessage("");
    try {
      await api.delete(`/internal/demo/scenarios/${id}/`);
      setMessage("Internal demo scenario deleted.");
      setRefresh((value) => value + 1);
    } catch (requestError) {
      setError(getErrorMessage(requestError));
    }
  }

  function selectJourney(event) {
    const journeyId = event.target.value;
    const journey = journeys.find((item) => String(item.id) === journeyId);
    const stops = journey?.route_details?.ordered_stops || [];
    setSelectedJourney(journeyId);
    setBoardingStopId(stops.length ? String(stops[0].stop.id) : "");
    setPassengerDestinationStopId(stops.length ? String(stops[stops.length - 1].stop.id) : "");
  }

  const chosenJourney = journeys.find((journey) => String(journey.id) === selectedJourney);
  const busResults = buses.results || [];
  const activeScenario = scenarios.find((scenario) => scenario.id === selectedScenarioId) || null;
  const eligibilityChecks = eligibility?.checks || [];
  return <section className="content">
    <header className="demo-page-header">
      <div>
        <p className="eyebrow">PRIVATE SANDBOX</p>
        <h1>Internal Demo Control</h1>
        <p>Controlled simulation of journeys and passenger communications. No real calls, SMS or payments are used.</p>
      </div>
      <div className="sandbox-status"><span aria-hidden="true" /> Sandbox isolated</div>
    </header>
    {error && <div className="alert error" role="alert">{error}</div>}
    {message && <div className="alert success" role="status">{message}</div>}
    <div className="demo-setup-grid">
      <form className="demo-setup-card" onSubmit={createScenario}>
        <div className="demo-card-heading"><div><p className="eyebrow">SCENARIO SETUP</p><h2>Configure isolated journey</h2></div></div>
        <div className="demo-form-grid">
          <label className="field field-full"><span>Search bus number, registration or name</span><input value={busSearch} onChange={(event) => { setBusSearch(event.target.value); setBusPage(1); }} placeholder="Search registered bus number or bus name" /></label>
          <label className="field"><span>Eligible bus</span><select required value={selectedBus} onChange={(event) => setSelectedBus(event.target.value)}>
            <option value="">Select a verified, demo-enabled bus</option>
            {busResults.map((bus) => <option key={bus.id} value={bus.id}>{bus.bus_number || bus.registration_number}{bus.bus_name ? ` — ${bus.bus_name}` : ""}</option>)}
          </select></label>
          {selectedBus && <label className="field"><span>Journey for selected bus</span><select required value={selectedJourney} onChange={selectJourney} disabled={journeysLoading}>
            <option value="">{journeysLoading ? "Loading journeys…" : "Select a verified journey"}</option>
            {journeys.map((journey) => <option key={journey.id} value={journey.id}>{journey.route_details.source_name} → {journey.route_details.destination_name} — {new Date(journey.departure_time).toLocaleString()}</option>)}
          </select></label>}
          {journeyError && <div className="alert error field-full" role="alert">Could not load journeys: {journeyError} <button className="text-button" type="button" onClick={() => setJourneyRetry((value) => value + 1)}>Retry journeys</button></div>}
          {selectedBus && chosenJourney && <>
            <label className="field"><span>Passenger boarding point</span><select required value={boardingStopId} onChange={(event) => setBoardingStopId(event.target.value)}>
              <option value="">Select a route stop</option>
              {(chosenJourney.route_details.ordered_stops || []).map((item) => <option key={item.stop.id} value={item.stop.id}>{item.stop.name}</option>)}
            </select></label>
            <label className="field"><span>Passenger destination</span><select required value={passengerDestinationStopId} onChange={(event) => setPassengerDestinationStopId(event.target.value)}>
              <option value="">Select a later route stop</option>
              {(chosenJourney.route_details.ordered_stops || []).map((item) => <option key={item.stop.id} value={item.stop.id}>{item.stop.name}</option>)}
            </select></label>
          </>}
          <label className="field"><span>Simulation movement speed</span><select value={simulationIntervalMs} onChange={(event) => setSimulationIntervalMs(Number(event.target.value))}>
            <option value="2000">0.5× — slower</option>
            <option value="1000">1× — normal</option>
            <option value="500">2× — faster</option>
          </select></label>
          <label className="field"><span>Scenario name</span><input required maxLength="120" value={form.name} onChange={(event) => setForm({ ...form, name: event.target.value })} /></label>
          <label className="field field-full"><span>Demo notes</span><textarea rows="3" maxLength="2000" value={form.notes} onChange={(event) => setForm({ ...form, notes: event.target.value })} /></label>
        </div>
        <div className="demo-pagination">
          <button className="button button-outline" type="button" disabled={!buses.previous || busesLoading} onClick={() => setBusPage((page) => page - 1)}>Previous buses</button>
          <button className="button button-outline" type="button" disabled={!buses.next || busesLoading} onClick={() => setBusPage((page) => page + 1)}>Next buses</button>
          <button className="button button-outline" type="button" disabled={busesLoading || eligibilityLoading} onClick={() => setBusRetry((value) => value + 1)}>Retry bus check</button>
          {busesLoading && <span role="status">Loading eligible buses…</span>}
        </div>
        {busError && <div className="alert error" role="alert">Could not load bus eligibility: {busError}</div>}
        {!busesLoading && !busResults.length && !busError && <div className="data-note" role="status">
          <p>{busSearch && eligibility?.counts?.eligible_buses ? "No eligible buses match this search." : eligibility?.message || "No eligible buses are available."}</p>
          {!busSearch && eligibility?.reasons?.length > 0 && <ul>{eligibility.reasons.map((reason) => <li key={reason}>{reason}</li>)}</ul>}
        </div>}
        {selectedBus && !journeysLoading && !journeyError && !journeys.length && <p className="data-note" role="status">No eligible journeys are linked to this bus. Check journey status, departure time, demo eligibility, and verified route/stops.</p>}
        {chosenJourney && <div className="demo-selected-route"><span className="status-tag">VERIFIED ROUTE REFERENCE</span><strong>{chosenJourney.route_details.source_name} → {chosenJourney.route_details.destination_name}</strong><span>Journey #{chosenJourney.id} · {chosenJourney.bus_number} · {new Date(chosenJourney.departure_time).toLocaleString()}</span></div>}
        <p className="data-note">Demo bookings, simulated GPS, alerts, and responses are stored separately and are never sent through production tracking or notification services.</p>
        <button className="button button-primary demo-create-button" disabled={saving || !selectedBus || !selectedJourney || !boardingStopId || !passengerDestinationStopId || eligibility?.demo_customer_ready === false}>{saving ? "Saving…" : "Create isolated demo booking"}</button>
      </form>
      <aside className="demo-readiness-card" aria-label="Eligibility and readiness">
        <div className="demo-card-heading"><div><p className="eyebrow">READINESS</p><h2>Eligibility checks</h2></div><span className={`readiness-badge ${eligibilityLoading ? "" : eligibility?.demo_customer_ready && (eligibility?.counts?.eligible_buses || 0) > 0 ? "ready" : "blocked"}`}>{eligibilityLoading ? "Checking" : eligibility?.demo_customer_ready && (eligibility?.counts?.eligible_buses || 0) > 0 ? "Ready" : "Action required"}</span></div>
        {eligibilityLoading ? <p role="status" className="data-note">Checking eligibility…</p>
          : eligibilityChecks.length ? <ul className="eligibility-list">{eligibilityChecks.map((check) => <li key={check.name} className={check.passed ? "passed" : "failed"}><span className="check-symbol" aria-hidden="true">{check.passed ? "✓" : "!"}</span><div><strong>{check.name}</strong><p>{check.passed ? check.detail : check.action}</p></div></li>)}</ul>
            : eligibility?.demo_customer_warning ? <p className="alert error" role="alert">{eligibility.demo_customer_warning}</p>
              : <p className="data-note">Eligibility details are unavailable. Use Retry bus check.</p>}
      </aside>
    </div>

    {activeScenario?.journey_details && <section className="demo-workspace" aria-labelledby="demo-workspace-title">
      <div className="demo-workspace-heading"><div><p className="eyebrow">LIVE SANDBOX</p><h2 id="demo-workspace-title">Journey simulation workspace</h2></div><span className={`status-tag ${activeScenario.status}`}>{activeScenario.status}</span></div>
      <div className="demo-overview">
        <div><span>Bus</span><strong>{activeScenario.bus_number}</strong></div>
        <div><span>Journey</span><strong>#{activeScenario.journey_id} · {activeScenario.source_label} → {activeScenario.destination_label}</strong></div>
        <div><span>Customer</span><strong>{activeScenario.passenger_username}</strong></div>
        <div><span>Stops</span><strong>{activeScenario.boarding_stop_name} → {activeScenario.destination_stop_name}</strong></div>
      </div>
      <div className="demo-workspace-grid">
        <article className="demo-map-card">
          <div className="demo-card-heading"><div><p className="eyebrow">LIVE ROUTE</p><h3>Simulated journey map</h3></div><span className="provider-label">SIMULATED GPS</span></div>
          <Suspense fallback={<p className="data-note" role="status">Preparing map…</p>}>
            <RouteMap
              route={activeScenario.route_details}
              vehiclePosition={activeScenario.current_latitude && activeScenario.current_longitude ? [Number(activeScenario.current_latitude), Number(activeScenario.current_longitude)] : null}
              routeProgressPercent={activeScenario.route_progress_percent}
              boardingStopId={activeScenario.boarding_stop_id}
              destinationStopId={activeScenario.destination_stop_id}
              currentStopIndex={activeScenario.started_at ? activeScenario.current_stop_index : null}
              targetStopIndex={activeScenario.started_at ? activeScenario.target_stop_index : null}
            />
          </Suspense>
          <div className="demo-progress-meta"><span>Current: <strong>{activeScenario.current_stop_name || "Not started"}</strong></span><span>Next: <strong>{activeScenario.target_stop_name || "Not selected"}</strong></span><span>Progress: <strong>{activeScenario.route_progress_percent == null ? "Not started" : `${activeScenario.route_progress_percent}%`}</strong></span><span>Speed: <strong>{simulationIntervalMs === 500 ? "2×" : simulationIntervalMs === 2000 ? "0.5×" : "1×"}</strong></span></div>
          {activeScenario.last_gps_at && <p className="map-simulated-position">SIMULATED position · {activeScenario.current_latitude}, {activeScenario.current_longitude}</p>}
        </article>
        <aside className="demo-control-column">
          <article className="demo-control-card">
            <p className="eyebrow">MOVEMENT CONTROLS</p><h3>Session control</h3>
            <div className="demo-control-buttons">
              {activeScenario.status === "ready" && <button className="button button-primary" disabled={busyScenario === activeScenario.id} onClick={() => controlScenario(activeScenario.id, "start")}>START BUS</button>}
              {["running", "paused"].includes(activeScenario.status) && <><button className="button button-outline" disabled={busyScenario === activeScenario.id || activeScenario.current_stop_index !== activeScenario.target_stop_index} onClick={() => controlScenario(activeScenario.id, "previous_stop")}>PREVIOUS STOP</button><button className="button button-outline" disabled={busyScenario === activeScenario.id || activeScenario.current_stop_index !== activeScenario.target_stop_index} onClick={() => controlScenario(activeScenario.id, "next_stop")}>NEXT STOP</button></>}
              {activeScenario.status === "running" && <button className="button button-outline" disabled={busyScenario === activeScenario.id} onClick={() => controlScenario(activeScenario.id, "pause")}>PAUSE</button>}
              {activeScenario.status === "paused" && <button className="button button-primary" disabled={busyScenario === activeScenario.id} onClick={() => controlScenario(activeScenario.id, "resume")}>RESUME</button>}
              {!["completed", "cancelled", "failed"].includes(activeScenario.status) && <><button className="button button-outline" disabled={busyScenario === activeScenario.id} onClick={() => controlScenario(activeScenario.id, "end")}>END DEMO</button><button className="button button-outline" disabled={busyScenario === activeScenario.id} onClick={() => controlScenario(activeScenario.id, "cancel")}>Cancel</button></>}
            </div>
          </article>
          <article className="demo-control-card demo-communications">
            <p className="eyebrow">PASSENGER PROTECTION</p><h3>Simulated communications</h3>
            <DemoCommunicationHistory events={activeScenario.alert_events} responses={activeScenario.passenger_responses} supportRequest={activeScenario.support_request} lifecycleEvents={[]} />
          </article>
        </aside>
      </div>
      <div className="demo-timeline"><h3>Event timeline</h3><DemoCommunicationHistory events={[]} responses={[]} lifecycleEvents={activeScenario.lifecycle_events} /></div>
    </section>}

    <div className="section-heading"><div><p className="eyebrow">SANDBOX DATA</p><h2>Demo sessions</h2></div></div>
    {loading ? <div className="journey-card skeleton" role="status">Loading demo scenarios…</div> : scenarios.length
      ? <div className="journey-list">{scenarios.map((scenario) => <article className={`journey-card demo-session-row ${selectedScenarioId === scenario.id ? "selected" : ""}`} key={scenario.id}>
        <div className="journey-card-top"><span className="status-tag">{scenario.data_classification}</span><div className="demo-session-actions"><button className="text-button" type="button" onClick={() => setSelectedScenarioId(scenario.id)}>Open workspace</button><button className="text-button" aria-label={`Delete ${scenario.name}`} onClick={() => deleteScenario(scenario.id)}>Delete</button></div></div>
        <h3>{scenario.name}</h3>
        {scenario.journey_details ? <>
          <p>{scenario.bus_number} · Journey #{scenario.journey_id} · {scenario.source_label} → {scenario.destination_label}</p>
          <p>Passenger stops: {scenario.boarding_stop_name || scenario.source_label} → {scenario.destination_stop_name || scenario.destination_label}</p>
          <p className="muted">Demo booking #{scenario.demo_booking_id} · designated customer {scenario.passenger_username || `#${scenario.passenger_id}`}</p>
          <p className="muted">Status: {scenario.status} · Current stop: {scenario.current_stop_name || "Not started"} · Target: {scenario.target_stop_name || "—"}</p>
          <p className="data-note">Route progress: {scenario.last_gps_at ? `${scenario.route_progress_percent ?? "Unavailable"}${scenario.route_progress_percent == null ? "" : "%"}` : "Not started"}</p>
          {scenario.last_gps_at && <p className="data-note">SIMULATED position · {scenario.current_latitude}, {scenario.current_longitude} · {new Date(scenario.last_gps_at).toLocaleString()}</p>}
          <DemoRouteStops route={scenario.route_details} currentStopIndex={scenario.current_stop_index} targetStopIndex={scenario.target_stop_index} hasStarted={Boolean(scenario.started_at)} />
          <div className="booking-actions">
            {scenario.status === "ready" && <button className="button button-primary" disabled={busyScenario === scenario.id} onClick={() => controlScenario(scenario.id, "start")}>Start simulation</button>}
            {scenario.status === "running" && <>
              <button className="button button-outline" disabled={busyScenario === scenario.id || scenario.current_stop_index !== scenario.target_stop_index} onClick={() => controlScenario(scenario.id, "previous_stop")}>Previous stop</button>
              <button className="button button-outline" disabled={busyScenario === scenario.id || scenario.current_stop_index !== scenario.target_stop_index} onClick={() => controlScenario(scenario.id, "next_stop")}>Next stop</button>
              <button className="button button-outline" disabled={busyScenario === scenario.id} onClick={() => controlScenario(scenario.id, "pause")}>Pause</button>
            </>}
            {scenario.status === "paused" && <>
              <button className="button button-primary" disabled={busyScenario === scenario.id} onClick={() => controlScenario(scenario.id, "resume")}>Resume</button>
              <button className="button button-outline" disabled={busyScenario === scenario.id || scenario.current_stop_index !== scenario.target_stop_index} onClick={() => controlScenario(scenario.id, "previous_stop")}>Previous stop</button>
              <button className="button button-outline" disabled={busyScenario === scenario.id || scenario.current_stop_index !== scenario.target_stop_index} onClick={() => controlScenario(scenario.id, "next_stop")}>Next stop</button>
            </>}
            {!["completed", "cancelled", "failed"].includes(scenario.status) && <>
              <button className="button button-outline" disabled={busyScenario === scenario.id} onClick={() => controlScenario(scenario.id, "end")}>End simulation</button>
              <button className="button button-outline" disabled={busyScenario === scenario.id} onClick={() => controlScenario(scenario.id, "cancel")}>Cancel simulation</button>
            </>}
          </div>
          <Suspense fallback={<p className="data-note" role="status">Preparing map…</p>}>
            <RouteMap
              route={scenario.route_details}
              vehiclePosition={scenario.current_latitude && scenario.current_longitude ? [Number(scenario.current_latitude), Number(scenario.current_longitude)] : null}
              routeProgressPercent={scenario.route_progress_percent}
              boardingStopId={scenario.boarding_stop_id}
              destinationStopId={scenario.destination_stop_id}
              currentStopIndex={scenario.started_at ? scenario.current_stop_index : null}
              targetStopIndex={scenario.started_at ? scenario.target_stop_index : null}
            />
          </Suspense>
          <DemoCommunicationHistory
            events={scenario.alert_events}
            responses={scenario.passenger_responses}
            supportRequest={scenario.support_request}
            lifecycleEvents={scenario.lifecycle_events}
          />
        </> : <>
          <p>{scenario.source_label} → {scenario.destination_label}</p>
          <p className="data-note">Legacy illustrative scenario. It is not linked to a real bus or journey.</p>
        </>}
        {scenario.notes && <p className="muted">{scenario.notes}</p>}
      </article>)}</div>
      : <div className="empty-state"><h3>No demo sessions yet</h3><p>Select an explicitly demo-enabled bus and journey to create the first isolated demo booking.</p></div>}
  </section>;
}

function speakDemoCall(content, language = "en-IN", onEnd, onError) {
  if (typeof window === "undefined") return false;
  if (!("speechSynthesis" in window) || !window.SpeechSynthesisUtterance) return;
  window.speechSynthesis.cancel();
  const utterance = new window.SpeechSynthesisUtterance(content);
  utterance.lang = language;
  utterance.onend = onEnd;
  utterance.onerror = onError;
  window.speechSynthesis.speak(utterance);
  return true;
}

function DemoCommunicationHistory({
  events = [],
  responses = [],
  supportRequest = null,
  lifecycleEvents = [],
  customerBookingId = null,
  onRefresh = () => {},
}) {
  const [callBusy, setCallBusy] = useState(null);
  const [callError, setCallError] = useState("");
  const speechAvailable = typeof window !== "undefined"
    && "speechSynthesis" in window
    && Boolean(window.SpeechSynthesisUtterance);
  if (!events.length && !responses.length && !supportRequest && !lifecycleEvents.length) return null;

  async function updateCall(event, action) {
    if (!customerBookingId || !event.call) return;
    const url = `/customer/demo/bookings/${customerBookingId}/calls/${event.call.id}/`;
    setCallBusy(event.call.id);
    setCallError("");
    try {
      const { data } = await api.post(url, { action });
      onRefresh();
      if (action === "play_message") {
        const complete = async () => {
          try {
            await api.post(url, { action: "complete" });
            onRefresh();
          } catch (requestError) {
            setCallError(getErrorMessage(requestError));
          }
        };
        const played = speakDemoCall(
          event.content,
          data.voice_language,
          complete,
          () => updateCall(event, "fail"),
        );
        if (!played) setCallError("Browser voice playback is unavailable. Use the completion button when ready.");
      } else if (action === "fail") {
        setCallError("Browser voice playback failed; the simulated call was marked failed.");
      }
    } catch (requestError) {
      setCallError(getErrorMessage(requestError));
    } finally {
      setCallBusy(null);
    }
  }

  const timeline = [
    ...events.map((event) => ({ ...event, itemType: "communication" })),
    ...responses.map((response) => ({ ...response, itemType: "response" })),
  ].sort((first, second) => new Date(first.created_at) - new Date(second.created_at));
  return <section className="data-note" aria-label="Demo communication and response history">
    <h4>Simulated calls, SMS, and passenger responses</h4>
    {callError && <p className="alert error" role="alert">{callError}</p>}
    {timeline.map((item) => item.itemType === "response"
      ? <article key={`response-${item.id}`}>
        <strong>Passenger response: {item.action.replaceAll("_", " ")}</strong>
        <p>{new Date(item.created_at).toLocaleString()}</p>
      </article>
      : <article className={item.channel === "voice" && customerBookingId ? "demo-call-card" : undefined} key={`event-${item.id}`}>
        <strong>{item.channel === "voice"
          ? `SIMULATED ${customerBookingId ? "INCOMING" : "OUTGOING"} CALL · ${(item.call?.status || item.status).replaceAll("_", " ").toUpperCase()}`
          : `SIMULATED SMS · ${item.status.replaceAll("_", " ").toUpperCase()}`}</strong>
        <p>{item.stage} · {new Date(item.created_at).toLocaleString()}</p>
        <p>{item.content}</p>
        {item.channel === "voice" && item.call && customerBookingId && <>
          <p>Voice language: {item.call.voice_language} · Status: {item.call.status.replaceAll("_", " ")}</p>
          {item.call.status === "ringing" && <>
            <button className="button button-primary small" type="button" disabled={callBusy === item.call.id} onClick={() => updateCall(item, "answer")}>Answer simulated call</button>
            <button className="button button-outline small" type="button" disabled={callBusy === item.call.id} onClick={() => updateCall(item, "miss")}>Miss call</button>
          </>}
          {item.call.status === "connected" && <button className="button button-primary small" type="button" disabled={callBusy === item.call.id} onClick={() => updateCall(item, "play_message")}>Play voice message</button>}
          {item.call.status === "message_playing" && <>
            <p role="status">{speechAvailable ? "Simulated voice message is playing in this browser." : "The simulated call message is ready; browser speech playback is unavailable."}</p>
            {(!speechAvailable || callError) && <button className="button button-outline small" type="button" disabled={callBusy === item.call.id} onClick={() => updateCall(item, "complete")}>Mark call complete</button>}
          </>}
        </>}
        {item.channel === "voice" && !customerBookingId && item.status !== "cancelled" && speechAvailable && <button className="text-button" type="button" onClick={() => speakDemoCall(item.content, item.call?.voice_language)}>Play simulated call audio</button>}
      </article>)}
    {supportRequest && <article className="demo-support-request">
      <strong>SIMULATED SUPPORT REQUEST · {supportRequest.status.replaceAll("_", " ").toUpperCase()}</strong>
      <p>{supportRequest.description}</p>
      <p>Recorded {new Date(supportRequest.created_at).toLocaleString()}. No production support ticket was created.</p>
    </article>}
    {lifecycleEvents.length > 0 && <section aria-label="Demo session lifecycle history">
      <h4>Demo session lifecycle</h4>
      <ol className="demo-lifecycle-history">
        {lifecycleEvents.map((event) => <li key={event.id}>
          <strong>{event.event_type.replaceAll("_", " ")}</strong>
          <span>{event.description} · {event.status}</span>
          <time dateTime={event.created_at}>{new Date(event.created_at).toLocaleString()}</time>
        </li>)}
      </ol>
    </section>}
  </section>;
}

function DemoRouteStops({ route, currentStopIndex = 0, targetStopIndex = 0, hasStarted = false }) {
  const stops = route?.ordered_stops || [];
  if (!stops.length) return null;
  return <ol className="demo-route-stops" aria-label="Ordered route stops">
    {stops.map((item, index) => {
      const state = !hasStarted ? "Not started"
        : index < currentStopIndex ? "Passed"
          : index === currentStopIndex ? "Current"
            : index === targetStopIndex ? "Next"
              : "Upcoming";
      return <li key={`${item.sequence}-${item.stop.id}`} aria-current={hasStarted && index === currentStopIndex ? "step" : undefined}>
        <span>{item.stop.name}</span><small>{state}</small>
      </li>;
    })}
  </ol>;
}

function JourneyDashboard({ user, searchOnly = false }) {
  const [journeys, setJourneys] = useState([]);
  const [search, setSearch] = useState({ query: "", source: "", destination: "", date: "", category: "all" });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [refresh, setRefresh] = useState(0);
  const [next, setNext] = useState(null);
  const [previous, setPrevious] = useState(null);
  const [pageUrl, setPageUrl] = useState("");
  const navigate = useNavigate();

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError("");
    const params = new URLSearchParams();
    Object.entries(search).forEach(([key, value]) => {
      if (value && key !== "category") params.set(key, value);
    });
    if (search.category !== "all") params.set("status_group", search.category);
    const url = pageUrl || `/journeys/?${params.toString()}`;
    api.get(url).then(({ data }) => {
      if (!active) return;
      setJourneys(data.results || []);
      setNext(data.next);
      setPrevious(data.previous);
    }).catch((requestError) => {
      if (active) setError(getErrorMessage(requestError));
    }).finally(() => {
      if (active) setLoading(false);
    });
    return () => { active = false; };
  }, [pageUrl, refresh, search]);

  function updateSearch(key, value) {
    setPageUrl("");
    setSearch((current) => ({ ...current, [key]: value }));
  }

  return (
    <section className="content">
      <div className="page-heading">
        <div>
          <p className="eyebrow">{searchOnly ? "FIND YOUR JOURNEY" : "YOUR JOURNEY, PROTECTED"}</p>
          <h1>{searchOnly ? "Search buses" : <>Good travel starts<br className="desktop-break" /> with peace of mind.</>}</h1>
          <p className="muted">{searchOnly ? "Search verified journey listings by route, date, bus or service." : "Discover available journeys and stay informed from boarding to arrival."}</p>
        </div>
        {!user && <button className="button button-primary" onClick={() => navigate("/login")}>Get started <ArrowRight size={17} /></button>}
      </div>

      <form className="search-panel" onSubmit={(event) => { event.preventDefault(); setPageUrl(""); setRefresh((value) => value + 1); }}>
        <label className="field"><span>From</span><div><MapPin size={17} /><input value={search.source} onChange={(e) => updateSearch("source", e.target.value)} placeholder="Source location" /></div></label>
        <label className="field"><span>To</span><div><MapPin size={17} /><input value={search.destination} onChange={(e) => updateSearch("destination", e.target.value)} placeholder="Destination" /></div></label>
        <label className="field"><span>Journey date</span><div><CalendarDays size={17} /><input type="date" value={search.date} onChange={(e) => updateSearch("date", e.target.value)} /></div></label>
        <label className="field field-wide"><span>Bus, service, operator or route</span><div><Search size={17} /><input value={search.query} onChange={(e) => updateSearch("query", e.target.value)} placeholder="Bus number, registration, name, fleet, RTC service or operator" /></div></label>
        <button className="button button-primary search-button" type="submit"><Search size={18} /> Search</button>
      </form>

      {!searchOnly && <div className="section-heading">
        <div><p className="eyebrow">JOURNEY DISCOVERY</p><h2>Verified journeys</h2></div>
        <button className="text-button" onClick={() => { setPageUrl(""); setRefresh((value) => value + 1); }}>Refresh</button>
      </div>}
      <div className="filter-row" role="group" aria-label="Journey status filter">
        {[["all", "All buses"], ["running", "Running now"], ["upcoming", "Upcoming"]].map(([value, label]) => (
          <button key={value} className={`filter-chip ${search.category === value ? "selected" : ""}`} onClick={() => updateSearch("category", value)}>{label}</button>
        ))}
      </div>

      {error && <div role="alert" className="alert error">{error} <button className="text-button" onClick={() => setRefresh((value) => value + 1)}>Try again</button></div>}
      {loading ? <div className="journey-list" aria-label="Loading journeys">{[1, 2].map((item) => <div className="journey-card skeleton" key={item} />)}</div> :
        journeys.length ? <div className="journey-list">{journeys.map((journey) => <JourneyCard key={journey.id} journey={journey} user={user} />)}</div> :
          <div className="empty-state"><span className="empty-icon"><BusFront size={23} /></span><h3>No verified journeys found</h3><p>Try changing your search, or check again later. BusTripAlert does not display unverified schedules or availability.</p></div>}
      {(next || previous) && <div className="pagination">
        <button className="button button-outline" disabled={!previous || loading} onClick={() => setPageUrl(previous)}>Previous</button>
        <span className="muted">Journey results</span>
        <button className="button button-outline" disabled={!next || loading} onClick={() => setPageUrl(next)}>Next</button>
      </div>}
      <p className="data-note">All schedules, route details, seat availability and live tracking are provided by the backend and are not assumed when unavailable.</p>
    </section>
  );
}

function OperatorTrackingPage() {
  const [journeys, setJourneys] = useState([]);
  const [updates, setUpdates] = useState([]);
  const [selectedJourney, setSelectedJourney] = useState("");
  const [coordinates, setCoordinates] = useState({ latitude: "", longitude: "" });
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  useEffect(() => {
    let active = true;
    setLoading(true);
    Promise.all([
      api.get("/operator/journeys/"),
      api.get("/operator/tracking/", selectedJourney ? { params: { journey: selectedJourney } } : undefined),
    ])
      .then(([journeyResponse, updateResponse]) => {
        if (!active) return;
        const ownedJourneys = (journeyResponse.data.results || []).filter((journey) => journey.journey_source === "private");
        setJourneys(ownedJourneys);
        setUpdates(updateResponse.data.results || []);
      })
      .catch((requestError) => { if (active) setError(getErrorMessage(requestError)); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [selectedJourney]);

  async function submitGps(event) {
    event.preventDefault();
    setSaving(true);
    setError("");
    setMessage("");
    try {
      await api.post("/tracking/updates/", {
        journey: Number(selectedJourney),
        event_id: typeof crypto.randomUUID === "function"
          ? crypto.randomUUID()
          : `${Date.now()}-${Math.random().toString(16).slice(2)}`,
        latitude: Number(coordinates.latitude),
        longitude: Number(coordinates.longitude),
        recorded_at: new Date().toISOString(),
      });
      setMessage("Operator-reported GPS update recorded. The update is fresh only for the recorded timestamp.");
      setCoordinates({ latitude: "", longitude: "" });
      const { data } = await api.get("/operator/tracking/", { params: { journey: selectedJourney } });
      setUpdates(data.results || []);
    } catch (requestError) {
      setError(getErrorMessage(requestError));
    } finally {
      setSaving(false);
    }
  }

  const selected = journeys.find((journey) => String(journey.id) === String(selectedJourney));
  const latest = updates[0];

  return <section className="content">
    <p className="eyebrow">OPERATOR WORKSPACE</p>
    <h1>Journey tracking</h1>
    <p className="muted">Submit operator-reported production GPS updates only for your own private journeys. RTC-linked journeys require a separately authorized GPS/feed integration.</p>
    {error && <div className="alert error" role="alert">{error}</div>}
    {message && <div className="alert success" role="status">{message}</div>}
    {loading ? <div className="journey-card skeleton" role="status">Loading owned journeys…</div> : <>
      <form className="auth-card support-form" onSubmit={submitGps}>
        <label className="field"><span>Owned journey</span>
          <select required value={selectedJourney} onChange={(event) => setSelectedJourney(event.target.value)}>
            <option value="">Select a private journey</option>
            {journeys.map((journey) => <option key={journey.id} value={journey.id}>
              {journey.source_name} → {journey.destination_name} · {new Date(journey.departure_time).toLocaleString()}
            </option>)}
          </select>
        </label>
        <div className="operator-grid">
          <label className="field"><span>Latitude</span><input required type="number" min="-90" max="90" step="0.000001" value={coordinates.latitude} onChange={(event) => setCoordinates({ ...coordinates, latitude: event.target.value })} /></label>
          <label className="field"><span>Longitude</span><input required type="number" min="-180" max="180" step="0.000001" value={coordinates.longitude} onChange={(event) => setCoordinates({ ...coordinates, longitude: event.target.value })} /></label>
        </div>
        <button className="button button-primary" disabled={saving || !selectedJourney}>{saving ? "Saving…" : "Record authorized GPS update"}</button>
      </form>
      {selected && latest && <article className="journey-card">
        <span className="status-tag">OPERATOR-REPORTED · NOT PROVIDER-VERIFIED</span>
        <h2>{selected.source_name} → {selected.destination_name}</h2>
        <p>Latest position: {latest.latitude}, {latest.longitude}</p>
        <p className="muted">Recorded at {new Date(latest.recorded_at).toLocaleString()}</p>
      </article>}
      {selected && !latest && <div className="empty-state"><h3>No GPS history for this journey</h3><p>BusTripAlert has not received an operator-reported update for the selected journey.</p></div>}
      {updates.length > 0 && <div className="section-heading"><div><p className="eyebrow">HISTORY</p><h2>Recent GPS updates</h2></div></div>}
      {updates.length > 0 && <div className="journey-list">{updates.map((update) => <article className="journey-card" key={update.event_id}>
        <strong>{update.latitude}, {update.longitude}</strong>
        <p className="muted">Recorded {new Date(update.recorded_at).toLocaleString()}</p>
      </article>)}</div>}
    </>}
  </section>;
}

function AlertHistory() {
  const [events, setEvents] = useState([]);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  useEffect(() => {
    let active = true;
    function load() {
      api.get("/alerts/").then(({ data }) => { if (active) setEvents(data.results || []); })
        .catch((requestError) => { if (active) setError(getErrorMessage(requestError)); })
        .finally(() => { if (active) setLoading(false); });
    }
    load();
    const interval = window.setInterval(load, 30000);
    return () => { active = false; window.clearInterval(interval); };
  }, []);
  return <section className="content"><p className="eyebrow">JOURNEY PROTECTION CENTRE</p><h1>Notifications</h1>
    {error && <div role="alert" className="alert error">{error}</div>}
    {loading ? <div className="journey-card skeleton" /> : events.length ? <div className="journey-list">{events.map((event) => <article key={event.id} className="journey-card">
      <div className="journey-card-top"><span className="status-tag">{event.status}</span><span className="provider-label">{event.channel === "voice" ? "Simulated voice event" : "Simulated SMS event"}</span></div>
      <p className="notification-content">{event.content}</p><small className="muted">{new Date(event.created_at).toLocaleString()}</small>
    </article>)}</div> : <div className="empty-state"><span className="empty-icon"><Bell size={20} /></span><h3>No notifications yet</h3><p>Protection alerts will appear here when the alert engine creates them. No calls or messages have been sent.</p></div>}
  </section>;
}

function OperatorDashboard() {
  const [buses, setBuses] = useState([]);
  const [journeys, setJourneys] = useState([]);
  const [routes, setRoutes] = useState([]);
  const [busForm, setBusForm] = useState({ registration_number: "", bus_name: "", fleet_name: "", capacity: "", seat_numbers: "" });
  const [journeyForm, setJourneyForm] = useState({ bus: "", route: "", departure_time: "", arrival_time: "" });
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [refresh, setRefresh] = useState(0);

  useEffect(() => {
    let active = true;
    Promise.all([api.get("/operator/buses/"), api.get("/operator/journeys/"), api.get("/routes/")])
      .then(([busResponse, journeyResponse, routeResponse]) => {
        if (!active) return;
        setBuses(busResponse.data.results || []);
        setJourneys(journeyResponse.data.results || []);
        setRoutes(routeResponse.data.results || []);
      })
      .catch((requestError) => { if (active) setError(getErrorMessage(requestError)); });
    return () => { active = false; };
  }, [refresh]);

  async function addBus(event) {
    event.preventDefault();
    setError("");
    setMessage("");
    try {
      await api.post("/operator/buses/", {
        ...busForm,
        capacity: Number(busForm.capacity),
        seat_numbers: busForm.seat_numbers.split(",").map((seat) => seat.trim()).filter(Boolean),
      });
      setBusForm({ registration_number: "", bus_name: "", fleet_name: "", capacity: "", seat_numbers: "" });
      setMessage("Bus submitted. It remains hidden from passengers until an administrator verifies it.");
      setRefresh((value) => value + 1);
    } catch (requestError) { setError(getErrorMessage(requestError)); }
  }

  async function addJourney(event) {
    event.preventDefault();
    setError("");
    setMessage("");
    try {
      await api.post("/operator/journeys/", {
        bus: Number(journeyForm.bus),
        route: Number(journeyForm.route),
        departure_time: new Date(journeyForm.departure_time).toISOString(),
        arrival_time: journeyForm.arrival_time ? new Date(journeyForm.arrival_time).toISOString() : null,
      });
      setJourneyForm({ bus: "", route: "", departure_time: "", arrival_time: "" });
      setMessage("Journey created using your verified bus and a verified route.");
      setRefresh((value) => value + 1);
    } catch (requestError) { setError(getErrorMessage(requestError)); }
  }

  return <section className="content">
    <p className="eyebrow">OPERATOR WORKSPACE</p><h1>Manage your journeys</h1>
    <p className="muted">Only your own buses and journeys are available here. Passenger listings require administrator verification.</p>
    <Link className="button button-outline" to="/operator/journeys/new">Open guided journey creation</Link>
    {error && <div role="alert" className="alert error">{error}</div>}
    {message && <div role="status" className="alert success">{message}</div>}
    <div className="operator-grid">
      <form className="auth-card" onSubmit={addBus}>
        <h2>Register a private bus</h2>
        <label className="field"><span>Registration number</span><input required value={busForm.registration_number} onChange={(e) => setBusForm({ ...busForm, registration_number: e.target.value })} /></label>
        <label className="field"><span>Bus name</span><input value={busForm.bus_name} onChange={(e) => setBusForm({ ...busForm, bus_name: e.target.value })} /></label>
        <label className="field"><span>Fleet name</span><input value={busForm.fleet_name} onChange={(e) => setBusForm({ ...busForm, fleet_name: e.target.value })} /></label>
        <label className="field"><span>Seat capacity</span><input required min="1" type="number" value={busForm.capacity} onChange={(e) => setBusForm({ ...busForm, capacity: e.target.value })} /></label>
        <label className="field"><span>Seat identifiers, comma separated</span><input required placeholder="A1, A2, A3" value={busForm.seat_numbers} onChange={(e) => setBusForm({ ...busForm, seat_numbers: e.target.value })} /></label>
        <button className="button button-primary">Submit for verification</button>
      </form>
      <form className="auth-card" onSubmit={addJourney}>
        <h2>Create a journey</h2>
        <label className="field"><span>Your verified bus</span><select required value={journeyForm.bus} onChange={(e) => setJourneyForm({ ...journeyForm, bus: e.target.value })}><option value="">Select bus</option>{buses.filter((bus) => bus.verified && bus.active).map((bus) => <option key={bus.id} value={bus.id}>{bus.bus_name || bus.registration_number}</option>)}</select></label>
        <label className="field"><span>Verified route</span><select required value={journeyForm.route} onChange={(e) => setJourneyForm({ ...journeyForm, route: e.target.value })}><option value="">Select route</option>{routes.map((route) => <option key={route.id} value={route.id}>{route.source_name} → {route.destination_name}</option>)}</select></label>
        <label className="field"><span>Departure</span><input required type="datetime-local" value={journeyForm.departure_time} onChange={(e) => setJourneyForm({ ...journeyForm, departure_time: e.target.value })} /></label>
        <label className="field"><span>Planned arrival (optional)</span><input type="datetime-local" value={journeyForm.arrival_time} onChange={(e) => setJourneyForm({ ...journeyForm, arrival_time: e.target.value })} /></label>
        <button className="button button-primary" disabled={!buses.some((bus) => bus.verified && bus.active) || !routes.length}>Create journey</button>
        {(!buses.some((bus) => bus.verified && bus.active) || !routes.length) && <p className="data-note">A verified bus and verified route are required before journey creation.</p>}
      </form>
    </div>
    <div className="section-heading"><div><p className="eyebrow">YOUR FLEET</p><h2>Registered buses</h2></div><button className="text-button" onClick={() => setRefresh((value) => value + 1)}>Refresh</button></div>
    {buses.length ? <div className="journey-list">{buses.map((bus) => <div className="journey-card fleet-row" key={bus.id}><strong><Link className="text-button" to={`/operator/buses/${bus.id}`}>{bus.bus_name || bus.registration_number}</Link></strong><span>{bus.registration_number}</span><span className={`status-tag ${bus.verified ? "running" : ""}`}>{bus.verified ? "Verified" : "Awaiting verification"}</span></div>)}</div> : <div className="empty-state"><p>No buses registered in your fleet yet.</p></div>}
    <div className="section-heading"><div><p className="eyebrow">SCHEDULE</p><h2>Your journeys</h2></div></div>
    {journeys.length ? <div className="journey-list">{journeys.map((journey) => <div className="journey-card" key={journey.id}><div className="journey-card-top"><span className="status-tag">{journey.status_label}</span><span className="provider-label">{journey.provider_label}</span></div><h3 className="booking-title"><Link className="text-button" to={`/operator/journeys/${journey.id}`}>{journey.source_name} → {journey.destination_name}</Link></h3><p className="muted">{new Date(journey.departure_time).toLocaleString()}</p></div>)}</div> : <div className="empty-state"><p>No journeys have been created.</p></div>}
  </section>;
}

function OperatorJourneyCreatePage() {
  const [method, setMethod] = useState("private");
  const [buses, setBuses] = useState([]);
  const [stops, setStops] = useState([]);
  const [routes, setRoutes] = useState([]);
  const [resourceError, setResourceError] = useState("");
  const [provider, setProvider] = useState("TGSRTC");
  const [sourceType, setSourceType] = useState("OFFICIAL");
  const [serviceQuery, setServiceQuery] = useState("");
  const [submittedServiceQuery, setSubmittedServiceQuery] = useState("");
  const [services, setServices] = useState([]);
  const [serviceCount, setServiceCount] = useState(0);
  const [serviceHasNext, setServiceHasNext] = useState(false);
  const [serviceHasPrevious, setServiceHasPrevious] = useState(false);
  const [servicePage, setServicePage] = useState(1);
  const [serviceRefresh, setServiceRefresh] = useState(0);
  const [serviceError, setServiceError] = useState("");
  const [serviceDatasetUnavailable, setServiceDatasetUnavailable] = useState(false);
  const [feedStatus, setFeedStatus] = useState(null);
  const [hasSearched, setHasSearched] = useState(false);
  const [selectedService, setSelectedService] = useState(null);
  const [searching, setSearching] = useState(false);
  const [journeyDate, setJourneyDate] = useState("");
  const [arrivalDate, setArrivalDate] = useState("");
  const [departureTime, setDepartureTime] = useState("");
  const [arrivalTime, setArrivalTime] = useState("");
  const [seatCapacity, setSeatCapacity] = useState("");
  const [seatNumbers, setSeatNumbers] = useState("");
  const [privateBus, setPrivateBus] = useState("");
  const [privateSource, setPrivateSource] = useState("");
  const [privateDestination, setPrivateDestination] = useState("");
  const [privateRoute, setPrivateRoute] = useState("");
  const [privateDeparture, setPrivateDeparture] = useState("");
  const [privateArrival, setPrivateArrival] = useState("");
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const [createdJourney, setCreatedJourney] = useState(null);

  useEffect(() => {
    let active = true;
    Promise.all([
      api.get("/operator/buses/"),
      api.get("/routes/?page_size=1000"),
      api.get("/stops/?page_size=1000"),
    ])
      .then(([busResponse, routeResponse, stopResponse]) => {
        if (!active) return;
        setBuses(busResponse.data.results || []);
        setRoutes(routeResponse.data.results || []);
        setStops(stopResponse.data.results || []);
      })
      .catch((requestError) => { if (active) setResourceError(getErrorMessage(requestError)); });
    return () => { active = false; };
  }, []);

  useEffect(() => {
    if (method !== "rtc") return undefined;
    let active = true;
    setSearching(true);
    setHasSearched(true);
    setServiceError("");
    setServiceDatasetUnavailable(false);
    setFeedStatus(null);
    api.get("/operator/rtc-feed-status/", {
      params: { provider, source_type: sourceType },
    }).then(({ data: status }) => {
      if (!active) return;
      setFeedStatus(status);
      if (!status.has_verified_services) {
        setServices([]);
        setServiceCount(status.record_count || 0);
        setServiceHasNext(false);
        setServiceHasPrevious(false);
        setServiceDatasetUnavailable(["UNAVAILABLE", "NOT_IMPORTED", "FAILED"].includes(status.import_status));
        setServiceError(status.reason_for_failure || "No verified services are currently available.");
        return null;
      }
      return api.get("/operator/rtc-services/", {
        params: {
          provider,
          source_type: sourceType,
          search: submittedServiceQuery,
          page: servicePage,
        },
      }).then(({ data }) => {
        if (!active) return;
        setServices(data.results || []);
        setServiceCount(data.count || 0);
        setServiceHasNext(Boolean(data.next));
        setServiceHasPrevious(Boolean(data.previous));
      });
    }).catch((requestError) => {
      if (!active) return;
      setServices([]);
      setServiceCount(0);
      setServiceHasNext(false);
      setServiceHasPrevious(false);
      setServiceDatasetUnavailable(requestError.response?.status === 503);
      setServiceError(getErrorMessage(requestError));
    }).finally(() => {
      if (active) setSearching(false);
    });
    return () => { active = false; };
  }, [method, provider, sourceType, submittedServiceQuery, servicePage, serviceRefresh]);

  const availableBuses = buses.filter((bus) => bus.verified && bus.active);
  const matchingRoutes = routes.filter((route) =>
    (!privateSource || String(route.source_id) === privateSource)
    && (!privateDestination || String(route.destination_id) === privateDestination),
  );
  const selectedBus = availableBuses.find((bus) => String(bus.id) === privateBus);
  const selectedRoute = matchingRoutes.find((route) => String(route.id) === privateRoute);
  const rtcStops = selectedService?.stop_times || [];
  const configuredSeats = seatNumbers.split(",").map((seat) => seat.trim()).filter(Boolean);
  const sourceTypeLabel = {
    OFFICIAL: "Official",
    AUTHORIZED: "Other authorized feed",
    COMMUNITY: "Community-maintained (unofficial)",
  }[sourceType];

  function chooseMethod(nextMethod) {
    setMethod(nextMethod);
    setSelectedService(null);
    setError("");
    setMessage("");
    setCreatedJourney(null);
  }

  function chooseRtcService(service) {
    const lastStop = service.stop_times?.[service.stop_times.length - 1];
    setSelectedService(service);
    setSeatCapacity("");
    setSeatNumbers("");
    setJourneyDate("");
    setArrivalDate("");
    setDepartureTime(defaultClockTime(service.stop_times?.[0]?.departure_time));
    setArrivalTime(defaultClockTime(lastStop?.arrival_time || lastStop?.departure_time));
    setError("");
    setMessage("");
  }

  function searchRtcServices(event) {
    event.preventDefault();
    setSelectedService(null);
    setServicePage(1);
    setSubmittedServiceQuery(serviceQuery.trim());
    setServiceRefresh((value) => value + 1);
  }

  function changeRtcProvider(nextProvider) {
    setProvider(nextProvider);
    setSourceType("OFFICIAL");
    setServiceQuery("");
    setSubmittedServiceQuery("");
    setSelectedService(null);
    setServicePage(1);
    setServiceRefresh((value) => value + 1);
  }

  function changeRtcSourceType(nextSourceType) {
    setSourceType(nextSourceType);
    setServiceQuery("");
    setSubmittedServiceQuery("");
    setSelectedService(null);
    setServicePage(1);
    setServiceRefresh((value) => value + 1);
  }

  async function createRtcJourney(event) {
    event.preventDefault();
    setError("");
    setMessage("");
    setBusy(true);
    try {
      const { data } = await api.post("/operator/rtc-journeys/", {
        service: selectedService.id,
        journey_date: journeyDate,
        arrival_date: arrivalDate || journeyDate,
        departure_time: departureTime,
        arrival_time: arrivalTime || null,
        seat_capacity: Number(seatCapacity),
        seat_numbers: configuredSeats,
      });
      setCreatedJourney(data);
      setMessage("BusTripAlert journey created and linked to the selected RTC service.");
    } catch (requestError) {
      setError(getErrorMessage(requestError));
    } finally {
      setBusy(false);
    }
  }

  async function createPrivateJourney(event) {
    event.preventDefault();
    setError("");
    setMessage("");
    setBusy(true);
    try {
      const { data } = await api.post("/operator/journeys/", {
        bus: Number(privateBus),
        route: Number(privateRoute),
        departure_time: new Date(privateDeparture).toISOString(),
        arrival_time: privateArrival ? new Date(privateArrival).toISOString() : null,
        seat_capacity: Number(seatCapacity),
        seat_numbers: configuredSeats,
      });
      setCreatedJourney(data);
      setMessage("Private BusTripAlert journey created.");
    } catch (requestError) {
      setError(getErrorMessage(requestError));
    } finally {
      setBusy(false);
    }
  }

  const now = new Date();
  const today = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}-${String(now.getDate()).padStart(2, "0")}`;

  return <section className="content">
    <p className="eyebrow">OPERATOR WORKSPACE</p>
    <h1>Create a BusTripAlert journey</h1>
    <p className="muted">Choose a private bus or link your journey to verified APSRTC/TGSRTC published service data.</p>
    {resourceError && <div role="alert" className="alert error">{resourceError}</div>}
    {error && <div role="alert" className="alert error">{error}</div>}
    {message && <div role="status" className="alert success">{message} {createdJourney && <Link className="text-button" to={`/operator/journeys/${createdJourney.id}`}>View journey</Link>}</div>}

    <div className="journey-list">
      <button type="button" className={`journey-card journey-option ${method === "private" ? "selected" : ""}`} aria-pressed={method === "private"} onClick={() => chooseMethod("private")}>
        <h2>Option A · Private bus</h2><p className="muted">Use one of your active, verified buses and a verified route.</p>
      </button>
      <button type="button" className={`journey-card journey-option ${method === "rtc" ? "selected" : ""}`} aria-pressed={method === "rtc"} onClick={() => chooseMethod("rtc")}>
        <h2>Option B · APSRTC / TGSRTC</h2><p className="muted">Select a service from an imported, verified feed. BusTripAlert manages separate journey seats.</p>
      </button>
    </div>

    {method === "private" ? <form className="auth-card support-form" onSubmit={createPrivateJourney}>
      <h2>Private bus journey details</h2>
      <label className="field"><span>Your active, verified bus</span><select required value={privateBus} onChange={(event) => {
        const bus = availableBuses.find((item) => String(item.id) === event.target.value);
        setPrivateBus(event.target.value);
        setSeatCapacity(bus ? String(bus.capacity) : "");
        setSeatNumbers(bus?.seat_numbers?.join(", ") || "");
      }}><option value="">Select bus</option>{availableBuses.map((bus) => <option key={bus.id} value={bus.id}>{bus.bus_name || bus.registration_number} · {bus.capacity} seats</option>)}</select></label>
      <label className="field"><span>Verified source stop</span><select required value={privateSource} onChange={(event) => {
        setPrivateSource(event.target.value);
        setPrivateRoute("");
      }}><option value="">Select source</option>{stops.map((stop) => <option key={stop.id} value={stop.id}>{stop.name}{stop.locality ? ` · ${stop.locality}` : ""}</option>)}</select></label>
      <label className="field"><span>Verified destination stop</span><select required value={privateDestination} onChange={(event) => {
        setPrivateDestination(event.target.value);
        setPrivateRoute("");
      }}><option value="">Select destination</option>{stops.filter((stop) => String(stop.id) !== privateSource).map((stop) => <option key={stop.id} value={stop.id}>{stop.name}{stop.locality ? ` · ${stop.locality}` : ""}</option>)}</select></label>
      <label className="field"><span>Matching verified route and ordered stops</span><select required value={privateRoute} onChange={(event) => setPrivateRoute(event.target.value)} disabled={!privateSource || !privateDestination}><option value="">Select route</option>{matchingRoutes.map((route) => <option key={route.id} value={route.id}>{route.route_code ? `${route.route_code} · ` : ""}{route.source_name} → {route.destination_name}</option>)}</select></label>
      {selectedRoute && <p className="data-note">Stops: {(selectedRoute.ordered_stops || []).map((item) => item.stop.name).join(" → ") || `${selectedRoute.source_name} → ${selectedRoute.destination_name}`}</p>}
      {selectedRoute && <RouteMapDisclosure routeId={selectedRoute.id} />}
      {privateSource && privateDestination && !matchingRoutes.length && <p className="data-note">No verified route connects the selected stops in this direction.</p>}
      {!routes.length && <p className="data-note">A verified route must be available before a journey can be created.</p>}
      <label className="field"><span>Journey date and departure</span><input required type="datetime-local" value={privateDeparture} onChange={(event) => setPrivateDeparture(event.target.value)} /></label>
      <label className="field"><span>Planned arrival (optional)</span><input type="datetime-local" value={privateArrival} onChange={(event) => setPrivateArrival(event.target.value)} /></label>
      <label className="field"><span>BusTripAlert seat capacity</span><input required min="1" max={selectedBus?.capacity || undefined} type="number" value={seatCapacity} onChange={(event) => setSeatCapacity(event.target.value)} /></label>
      <label className="field"><span>BusTripAlert seat identifiers, comma separated</span><input required placeholder="A1, A2, A3" value={seatNumbers} onChange={(event) => setSeatNumbers(event.target.value)} /></label>
      <p className="data-note">Configure one unique BusTripAlert seat identifier per seat. Private bus ownership and verification rules still apply.</p>
      <button className="button button-primary" disabled={busy || !availableBuses.length || !selectedRoute}>{busy ? "Creating…" : "Review and create private journey"}</button>
      {!availableBuses.length && <p className="data-note">An active, verified private bus is required. Register one from the operator dashboard.</p>}
    </form> : <div className="rtc-service-workflow">
      <form className="auth-card support-form" onSubmit={searchRtcServices}>
        <h2>1. Search published RTC services</h2>
        <label className="field"><span>Transport corporation</span><select value={provider} onChange={(event) => changeRtcProvider(event.target.value)}><option value="TGSRTC">TGSRTC</option><option value="APSRTC">APSRTC</option></select></label>
        {provider === "APSRTC" && <label className="field"><span>APSRTC data source</span><select value={sourceType} onChange={(event) => changeRtcSourceType(event.target.value)}>
          <option value="OFFICIAL">Official APSRTC dataset</option>
          <option value="COMMUNITY">Community-maintained APSRTC data (unofficial)</option>
          <option value="AUTHORIZED">Other authorized third-party feed</option>
        </select></label>}
        <label className="field"><span>Service number, name, route, source or destination</span><input value={serviceQuery} onChange={(event) => {
          setServiceQuery(event.target.value);
          setServices([]);
          setServiceCount(0);
          setServiceHasNext(false);
          setServiceHasPrevious(false);
          setHasSearched(false);
          setServiceError("");
        }} placeholder="Search imported service records" /></label>
        <button className="button button-primary" disabled={searching}>{searching ? "Loading services…" : serviceQuery.trim() ? "Search verified services" : "Show all verified services"}</button>
        <p className="data-note">Services load automatically when you choose this option or change provider. Search is optional. Only active, authorized, verified local-feed records appear.</p>
      </form>

      {feedStatus && <section className="rtc-feed-status" aria-label={`${provider} feed status`} aria-live="polite">
        <div className="journey-card-top">
          <strong>{feedStatus.provider} · {feedStatus.source_name || sourceTypeLabel}</strong>
          <span className={`status-tag ${feedStatus.import_status === "READY" ? "running" : ""}`}>{feedStatus.import_status}</span>
        </div>
        <dl className="rtc-feed-status-grid">
          <div><dt>Source type</dt><dd>{sourceTypeLabel}</dd></div>
          <div><dt>Import status</dt><dd>{feedStatus.import_status}</dd></div>
          <div><dt>Record count</dt><dd>{feedStatus.record_count} total · {feedStatus.verified_record_count} verified</dd></div>
          <div><dt>Last successful update</dt><dd>{feedStatus.last_successful_update ? new Date(feedStatus.last_successful_update).toLocaleString() : "Never"}</dd></div>
          {feedStatus.data_as_of && <div><dt>Dataset date</dt><dd>{feedStatus.data_as_of}</dd></div>}
          {feedStatus.freshness_note && <div><dt>Freshness review</dt><dd>{feedStatus.freshness_note}</dd></div>}
        </dl>
        {feedStatus.reason_for_failure && <p className="data-note"><strong>Status reason:</strong> {feedStatus.reason_for_failure}</p>}
        {feedStatus.license_name && <p className="data-note">License: {feedStatus.license_url ? <a href={feedStatus.license_url} target="_blank" rel="noreferrer">{feedStatus.license_name}</a> : feedStatus.license_name}</p>}
        {feedStatus.attribution && <p className="data-note">Attribution: {feedStatus.attribution}</p>}
        {feedStatus.source_notice && <p className="rtc-community-notice">{feedStatus.source_notice}</p>}
      </section>}

      {searching && <p className="data-note" role="status">Loading {provider} service data…</p>}
      {serviceError && <div className="rtc-service-error" role="alert">
        <p><strong>{rtcStatusHeading(provider, sourceType, feedStatus, serviceDatasetUnavailable)}</strong></p>
        <p>{serviceError}</p>
        <button className="button button-outline small" type="button" disabled={searching} onClick={() => setServiceRefresh((value) => value + 1)}>Retry</button>
      </div>}

      {services.length > 0 && !selectedService && <section className="rtc-service-results" aria-labelledby="rtc-service-results-heading">
        <div className="section-heading">
          <div><p className="eyebrow">AVAILABLE VERIFIED SERVICES</p><h2 id="rtc-service-results-heading">2. Matching services</h2></div>
          <span className="status-tag">{serviceCount} found</span>
        </div>
        <p className="data-note">These results are active entries in an approved local feed. They do not indicate live vehicle location or RTC seat availability.</p>
        <div className="journey-list">{services.map((service) => {
          const firstStop = service.stop_times?.[0];
          const lastStop = service.stop_times?.[service.stop_times.length - 1];
          return <button type="button" className="journey-card journey-option rtc-service-result" key={service.id} onClick={() => chooseRtcService(service)}>
            <div className="journey-card-top"><span className="provider-label">{service.provider} · {service.service_code}</span><span className="status-tag">{service.source_type} · {service.feed_version}</span></div>
            {service.source_notice && <p className="rtc-community-notice">{service.source_notice}</p>}
            <p className="data-note">Source: {service.feed_source_name || "Provider feed"}{service.last_successful_update ? ` · Updated ${new Date(service.last_successful_update).toLocaleString()}` : ""}</p>
            <h3 className="booking-title">{service.service_name}</h3>
            <p className="muted"><strong>{service.source_name}</strong> → <strong>{service.destination_name}</strong></p>
            <p className="muted">Route: {service.route_name} · {service.stop_times?.length || 0} published stops</p>
            {(firstStop?.departure_time || lastStop?.arrival_time || lastStop?.departure_time) && <p className="muted">
              Published schedule: {firstStop?.departure_time || "time unavailable"} – {lastStop?.arrival_time || lastStop?.departure_time || "time unavailable"}
            </p>}
            <span className="text-button">Review this service</span>
          </button>;
        })}</div>
        {(serviceHasPrevious || serviceHasNext) && <nav className="rtc-service-pagination" aria-label="RTC service results">
          <button type="button" className="button button-outline small" disabled={!serviceHasPrevious || searching} onClick={() => setServicePage((page) => Math.max(1, page - 1))}>Previous</button>
          <span>Page {servicePage}</span>
          <button type="button" className="button button-outline small" disabled={!serviceHasNext || searching} onClick={() => setServicePage((page) => page + 1)}>Next</button>
        </nav>}
      </section>}
      {hasSearched && !searching && services.length === 0 && !selectedService && !serviceError && <div className="empty-state"><p>{submittedServiceQuery ? `No verified ${provider} services matched “${submittedServiceQuery}”. Clear the search to browse all verified services.` : `The ${provider} feed is available, but has no verified services to display.`}</p></div>}

      {selectedService && <form className="auth-card support-form" onSubmit={createRtcJourney}>
        <div className="journey-card-top"><span className="provider-label">{selectedService.provider} · {selectedService.service_code}</span><span className="status-tag">{selectedService.source_type} · {selectedService.feed_version}</span></div>
        <h2>3. Review service and create your journey</h2>
        {selectedService.source_notice && <p className="rtc-community-notice">{selectedService.source_notice}</p>}
        <p className="muted">{selectedService.service_name}</p>
        <p className="data-note">Source: {selectedService.feed_source_name || "Provider feed"}{selectedService.last_successful_update ? ` · Last successful update ${new Date(selectedService.last_successful_update).toLocaleString()}` : ""}{selectedService.data_as_of ? ` · Data dated ${selectedService.data_as_of}` : ""}</p>
        {selectedService.freshness_note && <p className="data-note">Freshness review: {selectedService.freshness_note}</p>}
        {selectedService.license_name && <p className="data-note">License: {selectedService.license_url ? <a href={selectedService.license_url} target="_blank" rel="noreferrer">{selectedService.license_name}</a> : selectedService.license_name}</p>}
        <p><strong>Published route:</strong> {selectedService.source_name} → {selectedService.destination_name} · {selectedService.route_name}</p>
        <p className="muted">Source identifiers: route {selectedService.external_route_id} · trip {selectedService.external_trip_id}{selectedService.external_service_id ? ` · schedule ${selectedService.external_service_id}` : ""}</p>
        <ol className="rtc-stop-list">{rtcStops.map((stop) => <li key={`${stop.sequence}-${stop.stop_id}`}><strong>{stop.name}</strong>{stop.locality ? ` · ${stop.locality}` : ""}{stop.arrival_time || stop.departure_time ? ` · Published ${stop.arrival_time || stop.departure_time}${stop.departure_time && stop.departure_time !== stop.arrival_time ? ` – ${stop.departure_time}` : ""}` : ""}</li>)}</ol>
        <p className="data-note">{selectedService.route_geometry?.length ? `Published route geometry is available (${selectedService.route_geometry.length} points).` : "Route geometry was not included in this feed."} Schedule times above are static published data, not live GPS.</p>
        <p className="data-note">Source: <a href={selectedService.source_url} target="_blank" rel="noreferrer">{selectedService.source_url}</a> · {selectedService.attribution}</p>
        <p className="data-note">BusTripAlert does not own this RTC bus, change its official route or schedule, claim fares or RTC seat availability, or issue official RTC tickets. This is a separate BusTripAlert journey and seat inventory. Live GPS: {selectedService.live_gps_status}.</p>
        <label className="field"><span>BusTripAlert journey date</span><input required type="date" min={today} value={journeyDate} onChange={(event) => {
          setJourneyDate(event.target.value);
          if (!arrivalDate || arrivalDate === journeyDate) setArrivalDate(event.target.value);
        }} /></label>
        <div className="operator-grid">
          <label className="field"><span>BusTripAlert departure time (confirm)</span><input required type="time" value={departureTime} onChange={(event) => setDepartureTime(event.target.value)} /></label>
          <label className="field"><span>Arrival date (optional)</span><input type="date" min={journeyDate || today} value={arrivalDate} onChange={(event) => setArrivalDate(event.target.value)} /></label>
          <label className="field"><span>BusTripAlert planned arrival time</span><input type="time" value={arrivalTime} onChange={(event) => setArrivalTime(event.target.value)} /></label>
          <label className="field"><span>BusTripAlert seat capacity</span><input required min="1" type="number" value={seatCapacity} onChange={(event) => setSeatCapacity(event.target.value)} /></label>
        </div>
        <label className="field"><span>BusTripAlert seat identifiers, comma separated</span><input required placeholder="A1, A2, A3" value={seatNumbers} onChange={(event) => setSeatNumbers(event.target.value)} /></label>
        <p className="data-note">Review before creating: {journeyDate || "select a date"} · {departureTime || "set departure"}{arrivalTime ? ` to ${arrivalDate || journeyDate} ${arrivalTime}` : ""} · {seatCapacity || "set"} seats ({configuredSeats.length} identifiers).</p>
        <div className="booking-actions">
          <button className="button button-primary" disabled={busy || configuredSeats.length !== Number(seatCapacity) || !journeyDate || !departureTime}>{busy ? "Creating…" : "Create BusTripAlert journey"}</button>
          <button type="button" className="button button-outline" disabled={busy} onClick={() => setSelectedService(null)}>Choose another service</button>
        </div>
      </form>}
    </div>}
    <Link className="text-button" to="/operator/journeys">Back to operator journeys</Link>
  </section>;
}

function defaultClockTime(value) {
  if (!value) return "";
  const [hours, minutes] = String(value).split(":");
  if (Number(hours) > 23 || Number(minutes) > 59) return "";
  return `${String(hours).padStart(2, "0")}:${String(minutes).padStart(2, "0")}`;
}

function rtcStatusHeading(provider, sourceType, feedStatus, unavailable) {
  if (provider === "APSRTC" && sourceType === "OFFICIAL" && feedStatus?.import_status === "UNAVAILABLE") {
    return "Official APSRTC dataset unavailable.";
  }
  if (feedStatus?.import_status === "IMPORTING") return "Feed import in progress";
  if (feedStatus?.import_status === "REVIEW_REQUIRED") return "Imported services awaiting verification";
  if (feedStatus?.import_status === "EMPTY") return "Imported feed contains no services";
  if (feedStatus?.import_status === "FAILED") return "Dataset import failed";
  if (feedStatus?.import_status === "NOT_IMPORTED") return "Dataset not imported";
  if (unavailable) return `${provider} ${sourceType.toLowerCase()} data unavailable.`;
  return "RTC service data needs attention";
}

function JourneyCard({ journey, user }) {
  const [booking, setBooking] = useState(false);
  const [message, setMessage] = useState("");
  const [selectedSeat, setSelectedSeat] = useState("");
  const departure = journey.departure_time ? new Date(journey.departure_time) : null;
  const scheduledStops = journey.rtc_stop_times?.length
    ? journey.rtc_stop_times
    : (journey.route_details?.ordered_stops || []).map((item) => ({
      sequence: item.sequence,
      stop_id: item.stop.id,
      name: item.stop.name,
      locality: item.stop.locality,
    }));
  async function book() {
    if (!selectedSeat) return;
    setBooking(true);
    setMessage("");
    try {
      await api.post("/bookings/", { journey: journey.id, seat_number: selectedSeat });
      setMessage("Your seat is held for 10 minutes. Open My bookings to use the clearly labelled payment simulator.");
    } catch (error) { setMessage(getErrorMessage(error)); }
    finally { setBooking(false); }
  }
  return (
    <article className="journey-card">
      <div className="journey-card-top">
        <span className={`status-tag ${journey.status}`}>{journey.status_label || journey.status}</span>
        <span className="provider-label">{journey.provider_label || "Private operator"}</span>
      </div>
      {journey.rtc_service_name && <p className="muted">{journey.rtc_service_code} · {journey.rtc_service_name}</p>}
      {journey.rtc_source_notice && <p className="rtc-community-notice">{journey.rtc_source_notice}</p>}
      <div className="route-line">
        <div><strong>{journey.source_name || "Source unavailable"}</strong><small>{departure ? departure.toLocaleString() : "Departure not provided"}</small></div>
        <span className="route-connector"><span /> <ArrowRight size={15} /></span>
        <div className="route-destination"><strong>{journey.destination_name || "Destination unavailable"}</strong><small>{journey.arrival_time ? new Date(journey.arrival_time).toLocaleString() : "Arrival not provided"}</small></div>
      </div>
      <div className="journey-meta">
        <span><BusFront size={15} /> {journey.bus_display || "Bus details unavailable"}</span>
        {journey.registration_number && <span>Registration {journey.registration_number}</span>}
        {journey.operator_name && <span>Operator {journey.operator_name}</span>}
        <span><Clock3 size={15} /> GPS {journey.gps_status || "unavailable"}{journey.last_gps_update ? ` · ${new Date(journey.last_gps_update).toLocaleString()}` : ""}</span>
        <span><MapPin size={15} /> {journey.stop_count || 0} verified stops</span>
      </div>
      {scheduledStops.length > 0 && <details className="journey-stop-details">
        <summary>View ordered stops{journey.rtc_stop_times?.length ? " and published stop times" : ""}</summary>
        <ol className="rtc-stop-list">{scheduledStops.map((stop) => <li key={`${stop.sequence}-${stop.stop_id}`}>
          <strong>{stop.name}</strong>{stop.locality ? ` · ${stop.locality}` : ""}
          {stop.arrival_time || stop.departure_time ? ` · ${stop.arrival_time || stop.departure_time}${stop.departure_time && stop.departure_time !== stop.arrival_time ? ` – ${stop.departure_time}` : ""}` : ""}
        </li>)}</ol>
        {journey.rtc_stop_times?.length > 0 && <p className="data-note">Published static timetable data; not live GPS or an ETA.</p>}
      </details>}
      {journey.route_details?.id && <RouteMapDisclosure routeId={journey.route_details.id} />}
      {message && <p className="inline-message" role="status">{message}</p>}
      <div className="journey-card-footer">
        <span>{journey.seat_availability_label || "Seat availability not provided"}</span>
        {user?.role === "customer" && journey.bookable && journey.available_seats?.length > 0 && <div className="seat-picker">
          <select aria-label="Select an available seat" value={selectedSeat} onChange={(event) => setSelectedSeat(event.target.value)}>
            <option value="">Choose seat</option>
            {journey.available_seats.map((seat) => <option key={seat} value={seat}>{seat}</option>)}
          </select>
          <button className="button button-primary small" disabled={booking || !selectedSeat} onClick={book}>{booking ? "Please wait…" : "Hold seat"}</button>
        </div>}
      </div>
    </article>
  );
}

function RouteMapDisclosure({ routeId }) {
  const [open, setOpen] = useState(false);
  const [route, setRoute] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function toggleMap() {
    if (open) {
      setOpen(false);
      return;
    }
    setOpen(true);
    if (route) return;
    setLoading(true);
    setError("");
    try {
      const { data } = await api.get(`/routes/${routeId}/`);
      setRoute(data);
    } catch (requestError) {
      setError(getErrorMessage(requestError));
    } finally {
      setLoading(false);
    }
  }

  return <div className="route-map-disclosure">
    <button className="text-button" type="button" aria-expanded={open} onClick={toggleMap}>
      {open ? "Hide route map" : "View published route map"}
    </button>
    {open && <>
      {loading && <p className="data-note" role="status">Loading route geometry…</p>}
      {error && <p className="alert error" role="alert">{error}</p>}
      {route && <Suspense fallback={<p className="data-note" role="status">Preparing map…</p>}><RouteMap route={route} /></Suspense>}
      {route && <p className="data-note">Published static route geometry and stop coordinates. This is not live GPS or a navigational guarantee. Map tiles © OpenStreetMap contributors.</p>}
    </>}
  </div>;
}

function Login({ onLogin, panelRole }) {
  const [credentials, setCredentials] = useState({ username: "", password: "" });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const navigate = useNavigate();
  const location = useLocation();
  const role = panelRole || new URLSearchParams(location.search).get("role");
  const dashboardForPanel = {
    customer: "/customer/dashboard",
    operator: "/operator/dashboard",
    admin: "/admin/dashboard",
    demo: "/internal/demo-control",
  }[role] || "/customer/dashboard";
  const panelTitle = {
    customer: "Customer",
    operator: "Operator",
    admin: "Admin",
    demo: "Internal Demo",
  }[role] || "Customer";

  async function submit(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      const { data } = await api.post("/auth/token/", credentials);
      sessionStorage.setItem("accessToken", data.access);
      sessionStorage.setItem("refreshToken", data.refresh);
      const profile = await api.get("/auth/me/");
      sessionStorage.setItem("user", JSON.stringify(profile.data));
      onLogin(profile.data);
      navigate(dashboardPath(profile.data), { replace: true });
    } catch (requestError) { setError(getErrorMessage(requestError)); }
    finally { setBusy(false); }
  }
  return <section className="auth-wrap"><form className="auth-card" onSubmit={submit}>
    <p className="eyebrow">{panelTitle.toUpperCase()} PANEL</p><h1>{panelTitle} Login</h1><p className="muted">The authenticated backend role determines your destination. This panel is for {dashboardForPanel}.</p>
    <label className="field"><span>Username</span><input required autoComplete="username" value={credentials.username} onChange={(e) => setCredentials({ ...credentials, username: e.target.value })} /></label>
    <label className="field"><span>Password</span><input required type="password" autoComplete="current-password" value={credentials.password} onChange={(e) => setCredentials({ ...credentials, password: e.target.value })} /></label>
    {error && <p role="alert" className="alert error">{error}</p>}
    <button className="button button-primary full-width" disabled={busy}>{busy ? "Signing in…" : "Log in"}</button>
    {import.meta.env.VITE_PUBLIC_REGISTRATION_ENABLED === "true" && <p className="data-note">New to BusTripAlert? <Link className="text-button" to="/register">Create a customer account</Link></p>}
  </form></section>;
}

function RegistrationClosed() {
  return <section className="auth-wrap"><div className="auth-card">
    <p className="eyebrow">ACCOUNT SETUP</p>
    <h1>Registration is closed</h1>
    <p className="muted">Accounts are provisioned by an administrator. Public registration is disabled for this setup.</p>
    <Link className="button button-primary full-width" to="/login?role=customer">Customer Login</Link>
  </div></section>;
}

function Register({ onLogin }) {
  const [values, setValues] = useState({
    full_name: "",
    username: "",
    email: "",
    phone_number: "",
    password: "",
    confirm_password: "",
    preferred_voice_language: "en-IN",
  });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const navigate = useNavigate();
  async function submit(event) {
    event.preventDefault();
    setError("");
    if (values.password !== values.confirm_password) {
      setError("Passwords do not match.");
      return;
    }
    if (!/^\+[1-9]\d{7,14}$/.test(values.phone_number)) {
      setError("Enter a phone number with country code, such as +14155552671.");
      return;
    }
    const [first_name, ...lastName] = values.full_name.trim().split(/\s+/);
    if (!first_name) {
      setError("Enter your name.");
      return;
    }
    setBusy(true);
    try {
      await api.post("/auth/register/", {
        username: values.username,
        email: values.email,
        password: values.password,
        first_name,
        last_name: lastName.join(" "),
        phone_number: values.phone_number,
        preferred_voice_language: values.preferred_voice_language,
      });
      const { data } = await api.post("/auth/token/", { username: values.username, password: values.password });
      sessionStorage.setItem("accessToken", data.access);
      sessionStorage.setItem("refreshToken", data.refresh);
      const profile = await api.get("/auth/me/");
      sessionStorage.setItem("user", JSON.stringify(profile.data));
      onLogin(profile.data);
      navigate(dashboardPath(profile.data), { replace: true });
    } catch (requestError) { setError(getErrorMessage(requestError)); }
    finally { setBusy(false); }
  }
  return <section className="auth-wrap"><form className="auth-card auth-card-wide" onSubmit={submit}>
    <p className="eyebrow">START YOUR JOURNEY</p><h1>Create account</h1><p className="muted">Create a customer account to keep your journey details together.</p>
    <div className="auth-field-grid">
      <label className="field"><span>Full name</span><input required autoComplete="name" value={values.full_name} onChange={(e) => setValues({ ...values, full_name: e.target.value })} /></label>
      <label className="field"><span>Username</span><input required autoComplete="username" value={values.username} onChange={(e) => setValues({ ...values, username: e.target.value })} /></label>
      <label className="field"><span>Email</span><input required type="email" autoComplete="email" value={values.email} onChange={(e) => setValues({ ...values, email: e.target.value })} /></label>
      <label className="field"><span>Phone number with country code</span><input required type="tel" autoComplete="tel" placeholder="+14155552671" pattern="\+[1-9][0-9]{7,14}" value={values.phone_number} onChange={(e) => setValues({ ...values, phone_number: e.target.value })} /></label>
      <label className="field"><span>Password</span><input required minLength="8" type="password" autoComplete="new-password" value={values.password} onChange={(e) => setValues({ ...values, password: e.target.value })} /></label>
      <label className="field"><span>Confirm password</span><input required minLength="8" type="password" autoComplete="new-password" value={values.confirm_password} onChange={(e) => setValues({ ...values, confirm_password: e.target.value })} /></label>
      <label className="field"><span>Preferred voice language</span><select value={values.preferred_voice_language} onChange={(e) => setValues({ ...values, preferred_voice_language: e.target.value })}>
        <option value="en-IN">English</option>
        <option value="te-IN">Telugu</option>
        <option value="hi-IN">Hindi</option>
        <option value="ur-IN">Urdu</option>
      </select></label>
    </div>
    {error && <p role="alert" className="alert error">{error}</p>}
    <button className="button button-primary full-width" disabled={busy}>{busy ? "Creating account…" : "Create account"}</button>
    <p className="data-note">Already registered? <Link className="text-button" to="/login">Log in</Link></p>
  </form></section>;
}

function BookingsPage() {
  const [bookings, setBookings] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [refresh, setRefresh] = useState(0);
  useEffect(() => {
    let active = true;
    api.get("/bookings/").then(({ data }) => {
      if (active) setBookings(data.results || []);
    }).catch((requestError) => {
      if (active) setError(getErrorMessage(requestError));
    }).finally(() => {
      if (active) setLoading(false);
    });
    return () => { active = false; };
  }, [refresh]);

  async function simulatePayment(id) {
    try {
      await api.post(`/bookings/${id}/simulate-payment/`);
      setRefresh((value) => value + 1);
    } catch (requestError) { setError(getErrorMessage(requestError)); }
  }

  async function cancelBooking(id) {
    if (!window.confirm("Cancel this booking? The seat will be released.")) return;
    try {
      await api.post(`/bookings/${id}/cancel/`);
      setRefresh((value) => value + 1);
    } catch (requestError) { setError(getErrorMessage(requestError)); }
  }

  async function respondToJourney(id, action) {
    if (["cancel_reminders", "missed_bus"].includes(action)) {
      const confirmed = window.confirm(action === "cancel_reminders"
        ? "Cancel all reminder alerts for this booking?"
        : "Record that you missed the bus? This does not cancel or refund the ticket.");
      if (!confirmed) return;
    }
    try {
      const { data } = await api.post(`/bookings/${id}/responses/`, { action });
      setError("");
      window.alert(data.message);
      setRefresh((value) => value + 1);
    } catch (requestError) { setError(getErrorMessage(requestError)); }
  }
  return <section className="content">
    <div className="section-heading"><div><p className="eyebrow">YOUR TRIPS</p><h1>My bookings</h1></div><button className="text-button" onClick={() => setRefresh((value) => value + 1)}>Refresh</button></div>
    {error && <div role="alert" className="alert error">{error}</div>}
    {loading ? <div className="journey-card skeleton" /> : bookings.length ? <div className="journey-list">{bookings.map((booking) => <article className="journey-card" key={booking.id}>
      <div className="journey-card-top"><span className={`status-tag ${booking.status}`}>{booking.status.replaceAll("_", " ")}</span><span className="provider-label">Ticket {booking.ticket_code.slice(0, 8).toUpperCase()}</span></div>
      <h3 className="booking-title"><Link className="text-button" to={`/customer/bookings/${booking.id}`}>{booking.journey_route} · Seat {booking.seat_number}</Link></h3>
      <p className="muted">Payment status: {booking.payment_status.replaceAll("_", " ")}</p>
      <div className="booking-actions">
        {booking.status === "pending_payment" && <button className="button button-primary small" onClick={() => simulatePayment(booking.id)}>Simulate payment — no money charged</button>}
        {["pending_payment", "confirmed"].includes(booking.status) && <button className="button button-outline small" onClick={() => cancelBooking(booking.id)}>Cancel</button>}
      </div>
      {booking.status === "confirmed" && <div className="response-panel">
        <p className="eyebrow">PASSENGER RESPONSE</p>
        <p className="muted" role="status">
          Reminders: {booking.reminders_cancelled_at ? "Cancelled" : booking.alerts_paused ? "Paused" : "Active"}
        </p>
        <div className="booking-actions">
          <button className="filter-chip" onClick={() => respondToJourney(booking.id, "on_bus")}>I am in the bus</button>
          <button className="filter-chip" onClick={() => respondToJourney(booking.id, "coming")}>I am coming</button>
          <button className="filter-chip" onClick={() => respondToJourney(booking.id, "missed_bus")}>I missed the bus</button>
          {!booking.reminders_cancelled_at && <button className="filter-chip" onClick={() => respondToJourney(booking.id, booking.alerts_paused ? "resume_alerts" : "pause_alerts")}>
            {booking.alerts_paused ? "Resume alerts" : "Pause alerts"}
          </button>}
          {!booking.reminders_cancelled_at && <button className="filter-chip" onClick={() => respondToJourney(booking.id, "cancel_reminders")}>Cancel reminders</button>}
          <button className="filter-chip" onClick={() => respondToJourney(booking.id, "arrived")}>I have arrived</button>
          <button className="filter-chip" onClick={() => respondToJourney(booking.id, "human_support")}>Human support</button>
        </div>
      </div>}
      {booking.status === "confirmed" && booking.payment_status === "simulated" && <p className="data-note">This ticket was confirmed using the local payment simulator only; no money was charged.</p>}
      {booking.status === "cancelled" && <p className="data-note">This booking is cancelled.</p>}
    </article>)}</div> : <div className="empty-state"><span className="empty-icon"><BusFront size={22} /></span><h3>No bookings yet</h3><p>Your bookings will be listed here after you select an available seat on a verified journey.</p></div>}
  </section>;
}

function OperatorJourneyDetailPage() {
  const { journeyId } = useParams();
  const navigate = useNavigate();
  const [form, setForm] = useState({ departure_time: "", arrival_time: "" });
  const [journey, setJourney] = useState(null);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let active = true;
    api.get(`/operator/journeys/${journeyId}/`)
      .then(({ data }) => {
        if (!active) return;
        setJourney(data);
        const toInputValue = (value) => {
          if (!value) return "";
          const date = new Date(value);
          return new Date(date.getTime() - date.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
        };
        setForm({
          departure_time: toInputValue(data.departure_time),
          arrival_time: toInputValue(data.arrival_time),
        });
      })
      .catch((requestError) => { if (active) setError(getErrorMessage(requestError)); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [journeyId]);

  async function saveSchedule(event) {
    event.preventDefault();
    setError("");
    setMessage("");
    setBusy(true);
    try {
      const { data } = await api.patch(`/operator/journeys/${journeyId}/`, {
        departure_time: new Date(form.departure_time).toISOString(),
        arrival_time: form.arrival_time ? new Date(form.arrival_time).toISOString() : null,
      });
      setJourney(data);
      setMessage("Journey schedule updated.");
    } catch (requestError) {
      setError(getErrorMessage(requestError));
    } finally {
      setBusy(false);
    }
  }

  async function removeJourney() {
    if (!window.confirm("Delete this future BusTripAlert journey? Journeys with booking or GPS history cannot be deleted.")) return;
    setError("");
    setBusy(true);
    try {
      await api.delete(`/operator/journeys/${journeyId}/`);
      navigate("/operator/journeys", { replace: true });
    } catch (requestError) {
      setError(getErrorMessage(requestError));
    } finally {
      setBusy(false);
    }
  }

  return <section className="content">
    <p className="eyebrow">YOUR SCHEDULE</p><h1>Journey details</h1>
    {error && <div role="alert" className="alert error">{error}</div>}
    {message && <div role="status" className="alert success">{message}</div>}
    {loading ? <div className="journey-card skeleton" role="status">Loading journey…</div> : journey?.journey_source === "rtc" ? <article className="journey-card">
      <div className="journey-card-top"><span className="provider-label">{journey.provider_label}</span><span className="status-tag">{journey.status_label}</span></div>
      <h2>{journey.source_name} → {journey.destination_name}</h2>
      <p className="muted">{new Date(journey.departure_time).toLocaleString()} · {journey.rtc_provider} service {journey.rtc_service_code}</p>
      <p>BusTripAlert seats: {journey.seat_capacity} · GPS status: {journey.gps_status}</p>
      <p className="data-note">This only manages your BusTripAlert journey. Official RTC route and schedule information cannot be changed here; no RTC fare, seat availability, ticket, or live GPS is represented.</p>
      <p className="data-note">{journey.rtc_attribution} · <a href={journey.rtc_source_url} target="_blank" rel="noreferrer">{journey.rtc_source_url}</a></p>
      <ol className="rtc-stop-list">{(journey.route_details?.ordered_stops || []).map((item) => <li key={`${item.sequence}-${item.stop.id}`}>{item.stop.name}</li>)}</ol>
      <button type="button" className="button button-outline" disabled={busy} onClick={removeJourney}>Delete unused BusTripAlert journey</button>
    </article> : journey && <form className="auth-card support-form" onSubmit={saveSchedule}>
      <p className="muted">{journey.source_name} → {journey.destination_name} · {journey.status_label}</p>
      <p className="data-note">This screen updates only the schedule. Route and bus changes are restricted after passenger bookings exist.</p>
      <label className="field"><span>Departure</span><input required type="datetime-local" value={form.departure_time} onChange={(event) => setForm({ ...form, departure_time: event.target.value })} /></label>
      <label className="field"><span>Planned arrival (optional)</span><input type="datetime-local" value={form.arrival_time} onChange={(event) => setForm({ ...form, arrival_time: event.target.value })} /></label>
      <div className="booking-actions">
        <button className="button button-primary" disabled={busy}>{busy ? "Saving…" : "Save schedule"}</button>
        <button type="button" className="button button-outline" disabled={busy} onClick={removeJourney}>Delete unused journey</button>
      </div>
    </form>}
  </section>;
}

function SimplePage({ title, text }) {
  return <section className="content"><p className="eyebrow">BUS TRIP ALERT</p><h1>{title}</h1><div className="empty-state"><p>{text}</p></div></section>;
}

function BookingDetailPage() {
  const { bookingId } = useParams();
  const [booking, setBooking] = useState(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    api.get(`/bookings/${bookingId}/`)
      .then(({ data }) => { if (active) setBooking(data); })
      .catch((requestError) => { if (active) setError(getErrorMessage(requestError)); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [bookingId]);

  return <section className="content">
    <p className="eyebrow">YOUR TRIP</p><h1>Booking details</h1>
    {error && <div role="alert" className="alert error">{error}</div>}
    {loading ? <div className="journey-card skeleton" role="status">Loading booking…</div> : booking && <article className="journey-card">
      <div className="journey-card-top"><span className={`status-tag ${booking.status}`}>{booking.status.replaceAll("_", " ")}</span><span className="provider-label">Ticket {booking.ticket_code.slice(0, 8).toUpperCase()}</span></div>
      <h2 className="booking-title">{booking.journey_route}</h2>
      <p className="muted">Seat {booking.seat_number} · Payment {booking.payment_status.replaceAll("_", " ")}</p>
      {booking.status === "confirmed" && <p className="data-note">Payment used the simulator only; no money was charged.</p>}
      {booking.ticket_qr_payload && <div className="ticket-qr">
        <div role="img" aria-label="QR ticket">
          <QRCodeSVG value={booking.ticket_qr_payload} size={192} title={`Ticket ${booking.ticket_code}`} />
        </div>
        <p>Show this signed ticket code to the operator for database-backed validation. The QR image alone is not proof of a valid booking.</p>
      </div>}
      <Link className="button button-outline small" to="/customer/bookings">Back to bookings</Link>
    </article>}
  </section>;
}

function OperatorBookingsPage() {
  const [bookings, setBookings] = useState([]);
  const [ticketPayload, setTicketPayload] = useState("");
  const [validation, setValidation] = useState(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [validating, setValidating] = useState(false);

  useEffect(() => {
    let active = true;
    api.get("/operator/bookings/")
      .then(({ data }) => { if (active) setBookings(data.results || []); })
      .catch((requestError) => { if (active) setError(getErrorMessage(requestError)); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, []);

  async function validateTicket(event) {
    event.preventDefault();
    setError("");
    setValidation(null);
    setValidating(true);
    try {
      const { data } = await api.post("/operator/tickets/validate/", { ticket_payload: ticketPayload });
      setValidation(data);
    } catch (requestError) {
      setError(getErrorMessage(requestError));
    } finally {
      setValidating(false);
    }
  }

  return <section className="content">
    <p className="eyebrow">OPERATOR WORKSPACE</p><h1>Passenger bookings</h1>
    <p className="muted">Only bookings for journeys operated by your account are listed. No passenger phone number or email is exposed.</p>
    <form className="auth-card support-form ticket-validation" onSubmit={validateTicket}>
      <h2>Validate a ticket</h2>
      <label className="field"><span>Scanned QR ticket payload</span><input required autoComplete="off" value={ticketPayload} onChange={(event) => setTicketPayload(event.target.value)} /></label>
      <button className="button button-primary" disabled={validating}>{validating ? "Checking…" : "Validate ticket"}</button>
      {validation && <p className={`alert ${validation.valid ? "success" : "error"}`} role="status">
        {validation.valid
          ? `Valid ticket · ${validation.journey_route} · Seat ${validation.seat_number}`
          : "This ticket is not valid for travel."}
      </p>}
    </form>
    {error && <div role="alert" className="alert error">{error}</div>}
    <div className="section-heading"><div><p className="eyebrow">YOUR JOURNEYS</p><h2>Bookings for your fleet</h2></div></div>
    {loading ? <div className="journey-card skeleton" role="status">Loading bookings…</div> : bookings.length
      ? <div className="journey-list">{bookings.map((booking) => <article className="journey-card" key={booking.id}>
        <div className="journey-card-top"><span className={`status-tag ${booking.status}`}>{booking.status.replaceAll("_", " ")}</span><span className="provider-label">Passenger {booking.customer_username}</span></div>
        <h3 className="booking-title">{booking.journey_route} · Seat {booking.seat_number}</h3>
        <p className="muted">Boarding: {booking.boarding_stop_name || "Not selected"} · Destination: {booking.destination_stop_name || "Not selected"}</p>
      </article>)}</div>
      : <div className="empty-state"><p>No passenger bookings exist for your journeys.</p></div>}
  </section>;
}

function OperatorBusDetailPage() {
  const { busId } = useParams();
  const navigate = useNavigate();
  const [bus, setBus] = useState(null);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let active = true;
    api.get(`/operator/buses/${busId}/`)
      .then(({ data }) => { if (active) setBus({ ...data, seat_numbers_input: data.seat_numbers.join(", ") }); })
      .catch((requestError) => { if (active) setError(getErrorMessage(requestError)); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [busId]);

  async function updateBus(event) {
    event.preventDefault();
    setError("");
    setMessage("");
    setBusy(true);
    try {
      const { data } = await api.patch(`/operator/buses/${busId}/`, {
        bus_name: bus.bus_name,
        fleet_name: bus.fleet_name,
        active: bus.active,
        capacity: Number(bus.capacity),
        seat_numbers: bus.seat_numbers_input.split(",").map((seat) => seat.trim()).filter(Boolean),
      });
      setBus({ ...data, seat_numbers_input: data.seat_numbers.join(", ") });
      setMessage("Your bus details were updated.");
    } catch (requestError) { setError(getErrorMessage(requestError)); }
    finally { setBusy(false); }
  }

  async function deleteBus() {
    if (!window.confirm("Delete this bus? Buses with journey records cannot be deleted.")) return;
    setError("");
    setBusy(true);
    try {
      await api.delete(`/operator/buses/${busId}/`);
      navigate("/operator/buses", { replace: true });
    } catch (requestError) { setError(getErrorMessage(requestError)); }
    finally { setBusy(false); }
  }

  return <section className="content">
    <p className="eyebrow">YOUR FLEET</p><h1>Bus details</h1>
    {error && <div role="alert" className="alert error">{error}</div>}
    {message && <div role="status" className="alert success">{message}</div>}
    {loading ? <div className="journey-card skeleton" role="status">Loading bus…</div> : bus && <form className="auth-card support-form" onSubmit={updateBus}>
      <p className="data-note">Registration number is read-only. Active booking seats must remain in the configured inventory.</p>
      <label className="field"><span>Registration number</span><input value={bus.registration_number} disabled /></label>
      <label className="field"><span>Bus name</span><input value={bus.bus_name || ""} onChange={(event) => setBus({ ...bus, bus_name: event.target.value })} /></label>
      <label className="field"><span>Fleet name</span><input value={bus.fleet_name || ""} onChange={(event) => setBus({ ...bus, fleet_name: event.target.value })} /></label>
      <label className="field"><span>Seat capacity</span><input required min="1" type="number" value={bus.capacity} onChange={(event) => setBus({ ...bus, capacity: event.target.value })} /></label>
      <label className="field"><span>Seat identifiers, comma separated</span><input required value={bus.seat_numbers_input} onChange={(event) => setBus({ ...bus, seat_numbers_input: event.target.value })} /></label>
      <label className="checkbox-row"><input type="checkbox" checked={Boolean(bus.active)} onChange={(event) => setBus({ ...bus, active: event.target.checked })} /> Active</label>
      <div className="booking-actions">
        <button className="button button-primary" disabled={busy}>{busy ? "Saving…" : "Save bus details"}</button>
        <button type="button" className="button button-outline" disabled={busy} onClick={deleteBus}>Delete bus</button>
      </div>
    </form>}
  </section>;
}

function CustomerDemoTrips({ compact = false }) {
  const [bookings, setBookings] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [busyBooking, setBusyBooking] = useState(null);
  const [refresh, setRefresh] = useState(0);

  useEffect(() => {
    let active = true;
    function load() {
      api.get("/customer/demo/bookings/")
        .then(({ data }) => { if (active) setBookings(data.results || []); })
        .catch((requestError) => { if (active) setError(getErrorMessage(requestError)); })
        .finally(() => { if (active) setLoading(false); });
    }
    load();
    const timer = window.setInterval(load, 5000);
    return () => { active = false; window.clearInterval(timer); };
  }, [refresh]);

  async function respond(bookingId, action) {
    setBusyBooking(bookingId);
    setError("");
    setMessage("");
    try {
      const { data } = await api.post(`/customer/demo/bookings/${bookingId}/responses/`, { action });
      setMessage(data.message);
      setRefresh((value) => value + 1);
    } catch (requestError) {
      setError(getErrorMessage(requestError));
    } finally {
      setBusyBooking(null);
    }
  }

  return <section className="demo-passenger-section">
    <div className="section-heading"><div><p className="eyebrow">SIMULATED — INTERNAL DEMO ONLY</p><h2>{compact ? "Demo journey updates" : "Demo journey tracking"}</h2></div></div>
    {error && <div role="alert" className="alert error">{error}</div>}
    {message && <div role="status" className="alert success">{message}</div>}
    {loading ? <div className="journey-card skeleton" role="status">Loading demo journeys…</div> : bookings.length
      ? <div className="journey-list">{bookings.map((booking) => {
        const scenario = booking.scenario;
        const position = booking.latest_gps
          ? [Number(booking.latest_gps.latitude), Number(booking.latest_gps.longitude)]
          : null;
        return <article className="journey-card" key={booking.id}>
          <div className="journey-card-top"><span className="status-tag">SIMULATED</span><span className="provider-label">Demo booking #{booking.id}</span></div>
          <h3 className="booking-title">{scenario.source_label} → {scenario.destination_label}</h3>
          <p>Passenger boarding: {booking.boarding_stop_name} · Passenger destination: {booking.destination_stop_name}</p>
          <p className="muted">{scenario.bus_number} · Journey #{scenario.journey_id} · Demo session {scenario.id} · seat {booking.seat_number} · {scenario.status}</p>
          <p className="data-note">Position: {position ? `${position[0]}, ${position[1]}` : "Not started"} · Last simulated update: {booking.latest_gps ? new Date(booking.latest_gps.recorded_at).toLocaleString() : "Unavailable"}</p>
          <p className="data-note">Route progress: {scenario.last_gps_at ? `${scenario.route_progress_percent ?? "Unavailable"}${scenario.route_progress_percent == null ? "" : "%"}` : "Not started"}</p>
          <DemoRouteStops route={scenario.route_details} currentStopIndex={scenario.current_stop_index} targetStopIndex={scenario.target_stop_index} hasStarted={Boolean(scenario.started_at)} />
          {scenario.route_details && <Suspense fallback={<p className="data-note" role="status">Preparing map…</p>}>
            <RouteMap
              route={scenario.route_details}
              vehiclePosition={position}
              routeProgressPercent={scenario.route_progress_percent}
              boardingStopId={booking.boarding_stop_id}
              destinationStopId={booking.destination_stop_id}
              currentStopIndex={scenario.started_at ? scenario.current_stop_index : null}
              targetStopIndex={scenario.started_at ? scenario.target_stop_index : null}
            />
          </Suspense>}
          {booking.responses_allowed ? <div className="booking-actions">
            <button type="button" className="button button-outline" disabled={busyBooking === booking.id} onClick={() => respond(booking.id, "on_bus")}>I am on the demo bus</button>
            <button type="button" className="button button-outline" disabled={busyBooking === booking.id} onClick={() => respond(booking.id, "coming")}>I am coming</button>
            <button type="button" className="button button-outline" disabled={busyBooking === booking.id} onClick={() => respond(booking.id, "missed_bus")}>I missed the demo bus</button>
            {!booking.reminders_cancelled_at && <button type="button" className="button button-outline" disabled={busyBooking === booking.id} onClick={() => respond(booking.id, booking.alerts_paused ? "resume_alerts" : "pause_alerts")}>{booking.alerts_paused ? "Resume demo alerts" : "Pause demo alerts"}</button>}
            {!booking.reminders_cancelled_at && <button type="button" className="button button-outline" disabled={busyBooking === booking.id} onClick={() => respond(booking.id, "cancel_reminders")}>Cancel demo reminders</button>}
            <button type="button" className="button button-outline" disabled={busyBooking === booking.id} onClick={() => respond(booking.id, "arrived")}>I arrived</button>
            <button type="button" className="button button-outline" disabled={busyBooking === booking.id} onClick={() => respond(booking.id, "human_support")}>Request demo support</button>
          </div> : <p className="data-note">This demo session has ended; passenger responses are closed.</p>}
          <DemoCommunicationHistory
            events={booking.alert_events}
            responses={booking.passenger_responses}
            supportRequest={booking.support_request}
            lifecycleEvents={scenario.lifecycle_events}
            customerBookingId={booking.responses_allowed ? booking.id : null}
            onRefresh={() => setRefresh((value) => value + 1)}
          />
        </article>;
      })}</div>
      : <div className="empty-state"><p>No demo journey has been linked to this customer account.</p></div>}
  </section>;
}

function CustomerDashboard({ user }) {
  const [bookings, setBookings] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    api.get("/bookings/")
      .then(({ data }) => {
        if (active) setBookings(data.results || []);
      })
      .catch((requestError) => {
        if (active) setError(getErrorMessage(requestError));
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => { active = false; };
  }, []);

  const activeBookings = bookings.filter((booking) => booking.status === "confirmed");
  return <section className="content">
    <p className="eyebrow">CUSTOMER DASHBOARD</p>
    <h1>Welcome{user?.first_name ? `, ${user.first_name}` : ""}</h1>
    <p className="muted">Manage your bookings and journey protection from one place.</p>
    <div className="booking-actions">
      <Link className="button button-primary" to="/search">Search verified buses</Link>
      <Link className="button button-outline" to="/profile">Profile and preferences</Link>
    </div>
    {error && <div className="alert error" role="alert">{error}</div>}
    <div className="section-heading"><div><p className="eyebrow">YOUR TRIPS</p><h2>Recent bookings</h2></div><Link className="text-button" to="/bookings">View all bookings</Link></div>
    {loading ? <div className="journey-card skeleton" role="status">Loading your bookings…</div> : bookings.length ? <div className="journey-list">
      {bookings.slice(0, 3).map((booking) => <article className="journey-card" key={booking.id}>
        <div className="journey-card-top"><span className={`status-tag ${booking.status}`}>{booking.status.replaceAll("_", " ")}</span><span className="provider-label">Seat {booking.seat_number}</span></div>
        <h3 className="booking-title">{booking.journey_route}</h3>
        <p className="muted">Payment status: {booking.payment_status.replaceAll("_", " ")}</p>
      </article>)}
      {activeBookings.length > 0 && <p className="data-note">{activeBookings.length} confirmed journey{activeBookings.length === 1 ? "" : "s"} with protection details.</p>}
    </div> : <div className="empty-state"><h3>No bookings yet</h3><p>Your private bookings will appear here after you reserve a seat on a verified journey.</p></div>}
    <CustomerDemoTrips compact />
  </section>;
}

function ProfilePage({ onUpdate }) {
  const [form, setForm] = useState(() => {
    try { return JSON.parse(sessionStorage.getItem("user")) || {}; } catch { return {}; }
  });
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setMessage("");
    try {
      const { data } = await api.patch("/auth/me/", {
        first_name: form.first_name,
        last_name: form.last_name,
        preferred_voice_language: form.preferred_voice_language,
        voice_alerts_enabled: form.voice_alerts_enabled,
        sms_alerts_enabled: form.sms_alerts_enabled,
      });
      sessionStorage.setItem("user", JSON.stringify(data));
      onUpdate(data);
      setMessage("Profile preferences saved.");
    } catch (requestError) { setError(getErrorMessage(requestError)); }
    finally { setBusy(false); }
  }

  return <section className="content">
    <p className="eyebrow">ACCOUNT</p><h1>Profile and preferences</h1>
    <form className="auth-card support-form" onSubmit={submit}>
      <label className="field"><span>First name</span><input value={form.first_name || ""} onChange={(event) => setForm({ ...form, first_name: event.target.value })} /></label>
      <label className="field"><span>Last name</span><input value={form.last_name || ""} onChange={(event) => setForm({ ...form, last_name: event.target.value })} /></label>
      <label className="field"><span>Preferred AI voice language</span><select value={form.preferred_voice_language || "en-IN"} onChange={(event) => setForm({ ...form, preferred_voice_language: event.target.value })}>
        <option value="en-IN">English</option>
        <option value="te-IN">Telugu</option>
        <option value="hi-IN">Hindi</option>
        <option value="ur-IN">Urdu</option>
      </select></label>
      <label className="checkbox-row"><input type="checkbox" checked={Boolean(form.voice_alerts_enabled)} onChange={(event) => setForm({ ...form, voice_alerts_enabled: event.target.checked })} /> Voice/call preference enabled</label>
      <label className="checkbox-row"><input type="checkbox" checked={Boolean(form.sms_alerts_enabled)} onChange={(event) => setForm({ ...form, sms_alerts_enabled: event.target.checked })} /> SMS preference enabled</label>
      {error && <p role="alert" className="alert error">{error}</p>}
      {message && <p role="status" className="alert success">{message}</p>}
      <button className="button button-primary" disabled={busy}>{busy ? "Saving…" : "Save preferences"}</button>
    </form>
  </section>;
}

function ActiveJourneyPage() {
  const [bookings, setBookings] = useState([]);
  const [alerts, setAlerts] = useState([]);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    function load() {
      Promise.all([api.get("/bookings/"), api.get("/alerts/")])
        .then(([bookingResponse, alertResponse]) => {
          if (!active) return;
          setBookings((bookingResponse.data.results || []).filter((booking) => booking.status === "confirmed"));
          setAlerts(alertResponse.data.results || []);
        })
        .catch((requestError) => { if (active) setError(getErrorMessage(requestError)); })
        .finally(() => { if (active) setLoading(false); });
    }
    load();
    const interval = window.setInterval(load, 30000);
    return () => { active = false; window.clearInterval(interval); };
  }, []);

  return <section className="content">
    <p className="eyebrow">JOURNEY PROTECTION</p><h1>Active journey</h1>
    {error && <div role="alert" className="alert error">{error}</div>}
    {loading ? <div className="journey-card skeleton" /> : bookings.length ? <div className="journey-list">
      {bookings.map((booking) => <article className="journey-card" key={booking.id}>
        <div className="journey-card-top"><span className="status-tag running">Confirmed</span><span className="provider-label">Seat {booking.seat_number}</span></div>
        <h3 className="booking-title">{booking.journey_route}</h3>
        <p className="muted">Boarding reminders: {booking.boarding_alerts_stopped ? "Stopped" : "Active"}</p>
        <p className="muted">Destination reminders: {booking.destination_alerts_stopped ? "Stopped" : "Active"}</p>
      </article>)}
      {alerts.length > 0 && <div className="journey-card">
        <p className="eyebrow">RECENT PROTECTION EVENTS</p>
        {alerts.slice(0, 5).map((alert) => <p className="muted" key={alert.id}>{alert.stage}: {alert.status}</p>)}
      </div>}
    </div> : <div className="empty-state"><span className="empty-icon"><BusFront size={22} /></span><h3>No active confirmed journey</h3><p>Confirmed bookings with journey protection details will appear here.</p></div>}
    <CustomerDemoTrips />
  </section>;
}

function SupportPage() {
  const [tickets, setTickets] = useState([]);
  const [bookings, setBookings] = useState([]);
  const [form, setForm] = useState({ category: "other", subject: "", description: "", booking: "" });
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [loading, setLoading] = useState(true);
  const [refresh, setRefresh] = useState(0);

  useEffect(() => {
    let active = true;
    Promise.all([api.get("/support/tickets/"), api.get("/bookings/")])
      .then(([ticketResponse, bookingResponse]) => {
        if (!active) return;
        setTickets(ticketResponse.data.results || []);
        setBookings(bookingResponse.data.results || []);
      })
      .catch((requestError) => { if (active) setError(getErrorMessage(requestError)); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [refresh]);

  async function submit(event) {
    event.preventDefault();
    setError("");
    setMessage("");
    try {
      await api.post("/support/tickets/", {
        ...form,
        booking: form.booking ? Number(form.booking) : null,
      });
      setForm({ category: "other", subject: "", description: "", booking: "" });
      setMessage("Your support request was submitted.");
      setRefresh((value) => value + 1);
    } catch (requestError) { setError(getErrorMessage(requestError)); }
  }

  return <section className="content">
    <p className="eyebrow">HELP AND COMPLAINTS</p><h1>Support</h1>
    <p className="muted">Submit a support request or complaint tied to an optional booking. Nothing is resolved until it is reviewed and recorded.</p>
    {error && <div role="alert" className="alert error">{error}</div>}
    {message && <div role="status" className="alert success">{message}</div>}
    <form className="auth-card support-form" onSubmit={submit}>
      <h2>New request</h2>
      <label className="field"><span>Category</span><select value={form.category} onChange={(event) => setForm({ ...form, category: event.target.value })}>
        <option value="missed_bus">Missed bus assistance</option>
        <option value="booking">Booking</option>
        <option value="payment">Payment</option>
        <option value="gps">Tracking or GPS</option>
        <option value="alert">Journey alert</option>
        <option value="complaint">Complaint</option>
        <option value="other">Other</option>
      </select></label>
      <label className="field"><span>Related booking</span><select value={form.booking} onChange={(event) => setForm({ ...form, booking: event.target.value })}>
        <option value="">No related booking</option>
        {bookings.map((booking) => <option key={booking.id} value={booking.id}>Seat {booking.seat_number} — {booking.journey_route}</option>)}
      </select></label>
      <label className="field"><span>Subject</span><input required maxLength="160" value={form.subject} onChange={(event) => setForm({ ...form, subject: event.target.value })} /></label>
      <label className="field"><span>Description</span><textarea required rows="5" maxLength="5000" value={form.description} onChange={(event) => setForm({ ...form, description: event.target.value })} /></label>
      <button className="button button-primary">Submit request</button>
    </form>
    <div className="section-heading"><div><p className="eyebrow">YOUR REQUESTS</p><h2>Support history</h2></div><button className="text-button" onClick={() => setRefresh((value) => value + 1)}>Refresh</button></div>
    {loading ? <div className="journey-card skeleton" /> : tickets.length ? <div className="journey-list">{tickets.map((ticket) => <article className="journey-card" key={ticket.id}>
      <div className="journey-card-top"><span className={`status-tag ${ticket.status}`}>{ticket.status.replaceAll("_", " ")}</span><span className="provider-label">{ticket.category.replaceAll("_", " ")}</span></div>
      <h3 className="booking-title">{ticket.subject}</h3>
      <p className="muted">{ticket.description}</p>
      {ticket.resolution && <p className="data-note">Recorded resolution: {ticket.resolution}</p>}
      <small className="muted">{new Date(ticket.created_at).toLocaleString()}</small>
    </article>)}</div> : <div className="empty-state"><p>No support requests have been submitted.</p></div>}
  </section>;
}

export default App;
