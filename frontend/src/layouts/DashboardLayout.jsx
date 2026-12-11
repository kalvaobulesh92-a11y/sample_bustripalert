import React, { useCallback, useEffect, useState } from "react";
import { Link, NavLink, Outlet, useNavigate } from "react-router-dom";
import {
  Activity,
  Bell,
  Bot,
  Bus,
  Compass,
  CreditCard,
  FileText,
  HelpCircle,
  Home,
  LayoutDashboard,
  LogOut,
  MapPin,
  Menu,
  MessageSquare,
  Moon,
  Navigation,
  PlusCircle,
  Search,
  ShieldAlert,
  Sliders,
  Sun,
  Ticket,
  User,
  Users,
  X,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { useTheme } from "../context/ThemeContext";
import api from "../services/api";
import { useJourneySync } from "../hooks/useJourneySync";
import IncomingCallModal from "../components/IncomingCallModal";

const ROLE_MENUS = {
  CUSTOMER: [
    { to: "/customer", label: "Dashboard", icon: LayoutDashboard, end: true },
    { to: "/customer/search", label: "Search Buses", icon: Search },
    { to: "/customer/bookings", label: "My Bookings", icon: Ticket },
    { to: "/customer/active-journey", label: "Active Journey", icon: Compass },
    { to: "/customer/tracking", label: "Live Tracking", icon: Navigation },
    { to: "/customer/protection", label: "Journey Protection", icon: ShieldAlert },
    { to: "/customer/assistant", label: "AI Assistant", icon: Bot },
    { to: "/customer/notifications", label: "Notifications", icon: Bell },
    { to: "/customer/messages", label: "Messages & Calls", icon: MessageSquare },
    { to: "/customer/support", label: "Support", icon: HelpCircle },
    { to: "/customer/profile", label: "Profile", icon: User },
  ],
  OPERATOR: [
    { to: "/operator", label: "Dashboard", icon: LayoutDashboard, end: true },
    { to: "/operator/fleet", label: "My Fleet", icon: Bus },
    { to: "/operator/fleet/add", label: "Add Bus", icon: PlusCircle },
    { to: "/operator/journeys", label: "My Journeys", icon: Compass },
    { to: "/operator/journeys/create", label: "Create Journey", icon: MapPin },
    { to: "/operator/tracking", label: "Tracking", icon: Navigation },
    { to: "/operator/bookings", label: "Bookings", icon: Ticket },
    { to: "/operator/profile", label: "Profile & Pickups", icon: User },
  ],
  ADMIN: [
    { to: "/admin", label: "Dashboard", icon: LayoutDashboard, end: true },
    { to: "/admin/customers", label: "Customers", icon: Users },
    { to: "/admin/operators", label: "Operators", icon: ShieldAlert },
    { to: "/admin/fleet", label: "Fleet", icon: Bus },
    { to: "/admin/geography", label: "Geography", icon: MapPin },
    { to: "/admin/journeys", label: "Journeys", icon: Compass },
    { to: "/admin/bookings", label: "Bookings", icon: Ticket },
    { to: "/admin/payments", label: "Payments", icon: CreditCard },
    { to: "/admin/support", label: "Support", icon: HelpCircle },
    { to: "/admin/reports", label: "Reports", icon: Activity },
    { to: "/admin/audit-logs", label: "Audit Logs", icon: FileText },
  ],
  DEMO: [
    { to: "/internal-demo", label: "Demo Control", icon: Sliders, end: true },
  ],
};

export default function DashboardLayout() {
  const { user, logout } = useAuth();
  const { theme, toggleTheme } = useTheme();
  const navigate = useNavigate();
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [ringingCall, setRingingCall] = useState(null);

  const checkRingingCall = useCallback(async () => {
    if (user?.role !== "CUSTOMER") return;
    try {
      const res = await api.get("/messages/");
      const ringing = (res.data?.calls || []).find((c) => c.status === "RINGING");
      if (ringing) setRingingCall(ringing);
    } catch {
      // ignore polling error
    }
  }, [user?.role]);

  useEffect(() => {
    checkRingingCall();
  }, [checkRingingCall]);

  useJourneySync({
    enabled: user?.role === "CUSTOMER",
    pollIntervalMs: 6000,
    onEvent: (ev) => {
      if (ev?.type === "protection_alert" || ev?.type === "poll_tick") {
        checkRingingCall();
      }
    },
  });

  const menu = ROLE_MENUS[user?.role] || [];

  const handleLogout = async () => {
    await logout();
    navigate("/login");
  };

  return (
    <div className="app-shell">
      {sidebarOpen && <div className="sidebar-backdrop" onClick={() => setSidebarOpen(false)} />}

      <aside className={`sidebar ${sidebarOpen ? "open" : ""}`} aria-label="Dashboard Sidebar">
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", padding: "0.25rem 0.5rem" }}>
          <Link to="/" style={{ display: "flex", alignItems: "center", gap: "0.5rem", fontWeight: 800, fontSize: "1.08rem" }}>
            <span
              style={{
                width: "30px",
                height: "30px",
                borderRadius: "7px",
                background: "var(--brand-primary)",
                color: "#fff",
                display: "inline-flex",
                alignItems: "center",
                justifyContent: "center",
              }}
            >
              <Bus size={17} />
            </span>
            <span>BusTripAlert</span>
          </Link>
          <button type="button" className="btn btn-sm btn-secondary mobile-menu-btn" onClick={() => setSidebarOpen(false)} aria-label="Close sidebar">
            <X size={16} />
          </button>
        </div>

        <div style={{ marginTop: "0.65rem", padding: "0.5rem 0.65rem", background: "var(--bg-subtle)", borderRadius: "8px", fontSize: "0.8rem" }}>
          <div style={{ fontWeight: 700 }}>{user?.full_name}</div>
          <div style={{ color: "var(--text-muted)" }}>Role: {user?.role}</div>
        </div>

        <nav className="sidebar-nav">
          {menu.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.end}
                className={({ isActive }) => `sidebar-link ${isActive ? "active" : ""}`}
                onClick={() => setSidebarOpen(false)}
              >
                <Icon size={17} />
                <span>{item.label}</span>
              </NavLink>
            );
          })}
        </nav>

        <div style={{ display: "flex", flexDirection: "column", gap: "0.45rem", borderTop: "1px solid var(--border-color)", paddingTop: "0.75rem" }}>
          {user?.role !== "DEMO" && (
            <Link to="/" className="sidebar-link" onClick={() => setSidebarOpen(false)}>
              <Home size={17} />
              <span>Public Website</span>
            </Link>
          )}
          <button type="button" className="sidebar-link" style={{ border: "none", background: "transparent", width: "100%", textAlign: "left", cursor: "pointer" }} onClick={handleLogout}>
            <LogOut size={17} />
            <span>Logout</span>
          </button>
        </div>
      </aside>

      <div className="main-area">
        <header className="topbar">
          <div style={{ display: "flex", alignItems: "center", gap: "0.75rem" }}>
            <button type="button" className="btn btn-sm btn-secondary mobile-menu-btn" onClick={() => setSidebarOpen(true)} aria-label="Open sidebar">
              <Menu size={18} />
            </button>
            <span style={{ fontWeight: 700, fontSize: "0.95rem", color: "var(--text-secondary)" }}>
              {user?.role === "DEMO" ? "Internal Demo Control Environment" : "Smart Bus Journey Protection"}
            </span>
          </div>

          <div style={{ display: "flex", alignItems: "center", gap: "0.6rem" }}>
            <button type="button" className="btn btn-sm btn-secondary" onClick={toggleTheme} aria-label="Toggle theme">
              {theme === "light" ? <Moon size={16} /> : <Sun size={16} />}
            </button>
            {user?.role === "CUSTOMER" && (
              <Link to="/customer/notifications" className="btn btn-sm btn-outline" aria-label="Notifications">
                <Bell size={16} />
              </Link>
            )}
          </div>
        </header>

        <main className="main-content">
          <Outlet />
        </main>
      </div>

      {ringingCall && (
        <IncomingCallModal
          call={ringingCall}
          onClose={() => setRingingCall(null)}
          onUpdated={checkRingingCall}
        />
      )}
    </div>
  );
}
