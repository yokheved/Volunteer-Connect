import { useEffect, useState } from "react";
import {
  HeartHandshake,
  Inbox,
  LayoutDashboard,
  LogOut,
  Menu,
  Search,
  UserRound,
  X,
} from "lucide-react";
import { Link, NavLink } from "react-router-dom";

function navItems(roles) {
  const isClient = roles.includes("CLIENT");
  const isVolunteer = roles.includes("VOLUNTEER");
  const items = [];
  if (isClient) items.push({ to: "/search", label: "Find volunteers", icon: Search });
  // With both roles each dashboard is named; with one role it is just "Dashboard".
  if (isVolunteer) {
    items.push({
      to: "/dashboard",
      label: isClient ? "Volunteer dashboard" : "Dashboard",
      icon: LayoutDashboard,
    });
  }
  if (isClient) {
    items.push({
      to: "/client",
      label: isVolunteer ? "Client dashboard" : "Dashboard",
      icon: LayoutDashboard,
    });
  }
  items.push({ to: "/requests", label: "My requests", icon: Inbox });
  items.push({ to: "/", label: "Profile", icon: UserRound, end: true });
  return items;
}

// roles is null when nobody is logged in; then only the logo is shown.
export default function AppHeader({ roles, onLogout }) {
  const [menuOpen, setMenuOpen] = useState(false);

  useEffect(() => {
    if (!menuOpen) return undefined;
    function closeOnEscape(event) {
      if (event.key === "Escape") setMenuOpen(false);
    }
    document.addEventListener("keydown", closeOnEscape);
    return () => document.removeEventListener("keydown", closeOnEscape);
  }, [menuOpen]);

  return (
    <header className="app-header">
      <div className="app-header-inner">
        <Link to={roles ? "/" : "/login"} className="brand">
          <span className="brand-mark" aria-hidden="true">
            <HeartHandshake size={22} />
          </span>
          VolunteerConnect
        </Link>
        {roles ? (
          <>
            <button
              type="button"
              className="icon-button menu-toggle"
              aria-expanded={menuOpen}
              aria-controls="main-nav"
              aria-label={menuOpen ? "Close menu" : "Open menu"}
              onClick={() => setMenuOpen((open) => !open)}
            >
              {menuOpen ? <X aria-hidden="true" /> : <Menu aria-hidden="true" />}
            </button>
            <nav
              id="main-nav"
              aria-label="Main"
              className={menuOpen ? "main-nav open" : "main-nav"}
            >
              <ul>
                {navItems(roles).map(({ to, label, icon: Icon, end }) => (
                  <li key={to}>
                    <NavLink
                      to={to}
                      end={end}
                      className="nav-link"
                      onClick={() => setMenuOpen(false)}
                    >
                      <Icon aria-hidden="true" size={18} />
                      {label}
                    </NavLink>
                  </li>
                ))}
              </ul>
              <button type="button" className="ghost logout" onClick={onLogout}>
                <LogOut aria-hidden="true" size={18} />
                Log out
              </button>
            </nav>
          </>
        ) : null}
      </div>
    </header>
  );
}
