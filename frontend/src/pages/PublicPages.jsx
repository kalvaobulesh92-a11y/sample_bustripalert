import { ArrowRight, BusFront, MapPin, ShieldCheck } from "lucide-react";
import { Link } from "react-router-dom";

const features = [
  ["Verified bus search", "Search schedules and routes entered and verified by authorized users.", "Available"],
  ["Booking and tickets", "Reserve a configured seat; confirmed bookings show a signed QR payload that the assigned operator can verify.", "Available"],
  ["Live bus tracking", "GPS freshness is shown when authorized updates are available; a live map is not yet configured.", "In progress"],
  ["Journey reminders", "Boarding and destination events are simulated from authorized GPS updates.", "Simulated"],
  ["AI Journey Assistant", "An AI assistant is not configured in this release.", "Not configured"],
  ["Notifications and support", "Review simulated alert history and submit a support request.", "Available"],
];

export function PublicHeader() {
  return <header className="public-header">
    <Link className="public-brand" to="/" aria-label="BusTripAlert home">
      <span className="brand-mark"><BusFront size={22} /></span>
      <span><strong>BusTripAlert</strong><small>Never miss your bus</small></span>
    </Link>
    <nav aria-label="Public navigation">
      <Link to="/">Home</Link>
      <Link to="/about">About</Link>
      <Link to="/how-it-works">How it works</Link>
      <Link to="/search">Search buses</Link>
    </nav>
    <div className="public-actions">
      <Link className="button button-outline small" to="/login?role=customer">Customer Login</Link>
      {import.meta.env.VITE_PUBLIC_REGISTRATION_ENABLED === "true" && <Link className="button button-primary small" to="/register">Get started</Link>}
    </div>
  </header>;
}

export function PublicFooter() {
  return <footer className="public-footer">
    <div><strong>BusTripAlert</strong><p>Passenger-first journey protection, using verified information.</p></div>
    <nav aria-label="Footer navigation">
      <Link to="/about">About</Link>
      <Link to="/contact">Contact</Link>
      <Link to="/login?role=customer">Customer Login</Link>
      {import.meta.env.VITE_PUBLIC_REGISTRATION_ENABLED === "true" && <Link to="/register">Register</Link>}
      <Link to="/privacy">Privacy</Link>
      <Link to="/terms">Terms</Link>
    </nav>
    <small>Bus schedules and tracking are shown only when verified data is available.</small>
  </footer>;
}

function HeroArtwork() {
  return <div className="hero-artwork" role="img" aria-label="Illustration of a bus journey">
    <div className="hero-road" />
    <div className="hero-bus-art">
      <BusFront size={108} strokeWidth={1.15} aria-hidden="true" />
      <span>Bus travel, with more peace of mind</span>
    </div>
  </div>;
}

export function HomePage() {
  return <>
    <section className="public-hero">
      <div className="public-hero-copy">
        <p className="eyebrow">JOURNEY PROTECTION, MADE CLEAR</p>
        <h1>Never Miss Your Bus Again!</h1>
        <p>Smart Bus Journey Protection and Travel Assistance Platform.</p>
        <p className="muted">Find verified journeys and keep your booking and protection details together. Live location and operator data appear only when authorized information is available.</p>
        <div className="public-actions">
          <Link className="button button-primary" to="/search">Search buses <ArrowRight size={17} /></Link>
          <Link className="button button-outline" to={import.meta.env.VITE_PUBLIC_REGISTRATION_ENABLED === "true" ? "/register" : "/login?role=customer"}>
            {import.meta.env.VITE_PUBLIC_REGISTRATION_ENABLED === "true" ? "Get started" : "Customer Login"}
          </Link>
        </div>
      </div>
      <HeroArtwork />
    </section>

    <section className="public-section">
      <p className="eyebrow">THE TRAVEL CHALLENGE</p>
      <h2>More confidence between boarding and arrival</h2>
      <div className="public-card-grid public-problems">
        {[
          "Passengers can be unsure when to reach their boarding point.",
          "It can be difficult to know whether a bus is approaching.",
          "Remembering a selected destination during a journey can be stressful.",
          "Booking, journey updates and support are often spread across services.",
        ].map((text) => <article className="public-card" key={text}><p>{text}</p></article>)}
      </div>
    </section>

    <section className="public-section public-section-tint">
      <p className="eyebrow">HOW IT WORKS</p>
      <h2>A clear path through your journey</h2>
      <ol className="public-steps">
        {["Search verified buses", "Choose a listed journey", "Reserve an available configured seat", "Choose route stops when provided", "Review simulated protection updates", "Reach your destination with your trip details close at hand"].map((step, index) => (
          <li key={step}><span>{String(index + 1).padStart(2, "0")}</span>{step}</li>
        ))}
      </ol>
      <Link className="text-button" to="/how-it-works">See how it works <ArrowRight size={15} /></Link>
    </section>

    <section className="public-section">
      <p className="eyebrow">FEATURES AND AVAILABILITY</p>
      <h2>What BusTripAlert supports today</h2>
      <div className="public-card-grid">
        {features.map(([title, description, status]) => <article className="public-card feature-card" key={title}>
          <div className="feature-card-heading"><h3>{title}</h3><span className="status-tag">{status}</span></div>
          <p>{description}</p>
        </article>)}
      </div>
    </section>

    <section className="public-section public-why">
      <ShieldCheck size={34} />
      <div><p className="eyebrow">PASSENGER FIRST</p><h2>Useful information, without invented certainty</h2>
        <p>BusTripAlert is designed to make the journey easier to manage. It does not invent schedules, vehicle locations, arrival times, ratings or provider data. Simulated alerts and payments are clearly identified.</p>
      </div>
    </section>
  </>;
}

export function AboutPage() {
  return <section className="public-content">
    <p className="eyebrow">ABOUT BUS TRIP ALERT</p>
    <h1>A more supported bus journey</h1>
    <p>BusTripAlert brings verified journey listings, customer bookings, and journey-protection status into one place. The goal is to help passengers keep track of their trip from choosing a journey through arrival.</p>
    <p>Availability depends on information entered and verified by authorized operators or administrators. GPS integrations, RTC data and external communications are not connected unless explicitly configured.</p>
    <div className="public-callout"><MapPin size={20} /><span>We show locations and schedules only when the backend has verified data for them.</span></div>
    <Link className="button button-primary" to="/search">Explore verified journeys</Link>
  </section>;
}

export function HowItWorksPage() {
  return <section className="public-content">
    <p className="eyebrow">HOW IT WORKS</p>
    <h1>From search to arrival</h1>
    <ol className="public-steps public-steps-vertical">
      <li><span>01</span>Search by route, date, bus registration, bus name or fleet.</li>
      <li><span>02</span>Review only journeys backed by verified route and operator records.</li>
      <li><span>03</span>Select an available configured seat. An unexpired seat hold is created for checkout.</li>
      <li><span>04</span>Use the clearly labelled payment simulator. It does not charge money.</li>
      <li><span>05</span>Review booking details and simulated alert history. GPS-based alerts require fresh, authorized vehicle updates.</li>
    </ol>
    <p className="data-note">RTC feeds, live maps, browser voice assistance and real payment or messaging providers are not currently configured. QR tickets are signed and checked against the booking database by the assigned operator.</p>
    <Link className="button button-outline" to="/search">Search buses</Link>
  </section>;
}

export function ContactPage() {
  return <section className="public-content">
    <p className="eyebrow">CONTACT AND SUPPORT</p>
    <h1>How to get help</h1>
    <p>No public support email or telephone channel is configured for this application. We do not display fabricated contact details.</p>
    <div className="public-callout"><ShieldCheck size={20} /><span>After logging in, customers can submit a support request from the Support page. Requests are recorded for authorized review; no response time is promised.</span></div>
    <div className="public-actions">
      {import.meta.env.VITE_PUBLIC_REGISTRATION_ENABLED === "true" && <Link className="button button-primary" to="/register">Create an account</Link>}
      <Link className="button button-outline" to="/login?role=customer">Customer Login</Link>
    </div>
  </section>;
}

export function PolicyPage({ kind }) {
  const title = kind === "privacy" ? "Privacy information" : "Terms information";
  return <section className="public-content">
    <p className="eyebrow">BUS TRIP ALERT</p>
    <h1>{title}</h1>
    <p>A finalized {kind === "privacy" ? "privacy policy" : "terms of service"} has not been published for this application. Do not enter sensitive personal information beyond what is needed to test the current account and booking features.</p>
    <Link className="button button-outline" to="/">Return home</Link>
  </section>;
}

export function UnavailablePage({ title, message }) {
  return <section className="public-content">
    <p className="eyebrow">NOT CONFIGURED</p>
    <h1>{title}</h1>
    <p>{message}</p>
  </section>;
}
