import React, { useState } from "react";
import { Link, NavLink, Outlet } from "react-router-dom";
import { Bus, Menu, Moon, Sun, X } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { useTheme } from "../context/ThemeContext";

export function getDashboardHomePath(role) {
  switch (role) {
    case "CUSTOMER":
      return "/customer";
    case "OPERATOR":
      return "/operator";
    case "ADMIN":
      return "/admin";
    case "DEMO":
      return "/internal-demo";
    default:
      return "/";
  }
}

export default function PublicLayout() {
  const { user } = useAuth();
  const { theme, toggleTheme } = useTheme();
  const [mobileOpen, setMobileOpen] = useState(false);

  const navItems = [
    { to: "/", label: "Home", end: true },
    { to: "/about", label: "About" },
    { to: "/how-it-works", label: "How It Works" },
    { to: "/search", label: "Search Buses" },
    { to: "/contact", label: "Contact" },
  ];

  return (
    <div style={{ minHeight: "100vh", display: "flex", flexDirection: "column" }}>
      <header
        style={{
          background: "var(--bg-surface)",
          borderBottom: "1px solid var(--border-color)",
          position: "sticky",
          top: 0,
          zIndex: 40,
        }}
      >
        <div
          className="container"
          style={{
            height: "66px",
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            gap: "1rem",
          }}
        >
          <Link to="/" style={{ display: "flex", alignItems: "center", gap: "0.55rem", fontWeight: 800, fontSize: "1.18rem" }}>
            <span
              style={{
                width: "34px",
                height: "34px",
                borderRadius: "8px",
                background: "var(--brand-primary)",
                color: "#ffffff",
                display: "inline-flex",
                alignItems: "center",
                justifyContent: "center",
              }}
            >
              <Bus size={19} />
            </span>
            <span>BusTripAlert</span>
          </Link>

          <nav aria-label="Public Navigation" style={{ display: "flex", alignItems: "center", gap: "1.1rem" }} className="desktop-nav">
            {navItems.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.end}
                style={({ isActive }) => ({
                  fontWeight: isActive ? 700 : 500,
                  color: isActive ? "var(--brand-primary)" : "var(--text-secondary)",
                  fontSize: "0.94rem",
                })}
              >
                {item.label}
              </NavLink>
            ))}
          </nav>

          <div style={{ display: "flex", alignItems: "center", gap: "0.55rem" }}>
            <button
              type="button"
              className="btn btn-sm btn-secondary"
              onClick={toggleTheme}
              aria-label={`Switch to ${theme === "light" ? "dark" : "light"} theme`}
            >
              {theme === "light" ? <Moon size={16} /> : <Sun size={16} />}
            </button>

            {user ? (
              <Link to={getDashboardHomePath(user.role)} className="btn btn-sm btn-primary">
                Go to Dashboard
              </Link>
            ) : (
              <>
                <Link to="/login" className="btn btn-sm btn-outline">
                  Login
                </Link>
                <Link to="/register" className="btn btn-sm btn-primary">
                  Register
                </Link>
              </>
            )}

            <button
              type="button"
              className="btn btn-sm btn-secondary mobile-menu-btn"
              onClick={() => setMobileOpen((v) => !v)}
              aria-label="Toggle navigation menu"
            >
              {mobileOpen ? <X size={18} /> : <Menu size={18} />}
            </button>
          </div>
        </div>

        {mobileOpen && (
          <div style={{ padding: "0.75rem 1.25rem", borderTop: "1px solid var(--border-color)", display: "flex", flexDirection: "column", gap: "0.5rem" }}>
            {navItems.map((item) => (
              <NavLink key={item.to} to={item.to} end={item.end} onClick={() => setMobileOpen(false)}>
                {item.label}
              </NavLink>
            ))}
          </div>
        )}
      </header>

      <main style={{ flex: 1 }}>
        <Outlet />
      </main>

      <footer
        style={{
          background: "var(--color-black)",
          color: "#f5f5f5",
          padding: "2rem 0",
          marginTop: "3rem",
        }}
      >
        <div className="container" style={{ display: "flex", flexWrap: "wrap", justifyContent: "space-between", gap: "1.5rem" }}>
          <div>
            <strong style={{ fontSize: "1.05rem" }}>BusTripAlert — Never Miss Your Bus Again!</strong>
            <p style={{ margin: "0.4rem 0 0", color: "var(--color-lavender-grey)", fontSize: "0.86rem", maxWidth: "460px" }}>
              Smart Bus Journey Protection and Travel Assistance Platform starting in Hyderabad, Telangana & Andhra Pradesh.
              Independent journey protection platform (not an official APSRTC/TGSRTC booking portal).
            </p>
          </div>
          <div style={{ display: "flex", gap: "1.5rem", fontSize: "0.9rem" }}>
            <Link to="/about">About</Link>
            <Link to="/how-it-works">How It Works</Link>
            <Link to="/search">Search Buses</Link>
            <Link to="/contact">Contact</Link>
          </div>
        </div>
      </footer>
    </div>
  );
}
