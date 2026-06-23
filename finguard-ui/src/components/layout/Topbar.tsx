import { useState } from "react";
import { useLocation, Link } from "react-router-dom";
import { Menu, Bell, Search, ChevronRight } from "lucide-react";
import { cn } from "@/lib/utils";
import { useAppSelector } from "@/store";
import { useGetAlertStatsQuery } from "@/store/api/alertsApi";
import NotificationPanel from "./NotificationPanel";

// Map routes to breadcrumb labels
const BREADCRUMBS: Record<string, { label: string; parent?: string }> = {
  "/dashboard":    { label: "Dashboard" },
  "/transactions": { label: "Transactions" },
  "/alerts":       { label: "Alerts" },
  "/accounts":     { label: "Accounts" },
  "/prediction":   { label: "Fraud Prediction" },
  "/analytics":    { label: "Analytics" },
  "/reports":      { label: "Reports" },
  "/settings":     { label: "Settings" },
};

interface TopbarProps {
  onMenuClick: () => void;
}

export default function Topbar({ onMenuClick }: TopbarProps) {
  const location = useLocation();
  const { user } = useAppSelector((s) => s.auth);
  const [notifOpen, setNotifOpen] = useState(false);
  const [searchOpen, setSearchOpen] = useState(false);

  const { data: alertStats } = useGetAlertStatsQuery({});
  const openCount = (alertStats?.by_status?.open ?? 0) + (alertStats?.by_status?.investigating ?? 0);

  const crumb = BREADCRUMBS[location.pathname];

  return (
    <header className="h-16 bg-white border-b border-slate-200 flex items-center px-4 md:px-6 gap-3 flex-shrink-0 relative z-10">
      {/* Mobile menu button */}
      <button
        onClick={onMenuClick}
        className="lg:hidden p-2 rounded-lg text-slate-500 hover:bg-slate-100 transition-colors"
        aria-label="Open menu"
      >
        <Menu className="w-5 h-5" />
      </button>

      {/* Breadcrumbs */}
      <nav aria-label="Breadcrumb" className="flex items-center gap-1.5 text-sm min-w-0">
        <Link to="/dashboard" className="text-slate-400 hover:text-slate-600 transition-colors hidden sm:block">
          Home
        </Link>
        {crumb && (
          <>
            <ChevronRight className="w-3.5 h-3.5 text-slate-300 flex-shrink-0 hidden sm:block" />
            <span className="font-semibold text-slate-800 truncate">{crumb.label}</span>
          </>
        )}
      </nav>

      <div className="flex-1" />

      {/* Search */}
      <div className="relative">
        {searchOpen ? (
          <input
            autoFocus
            type="search"
            placeholder="Search transactions…"
            onBlur={() => setSearchOpen(false)}
            className="w-48 md:w-64 h-9 pl-9 pr-3 rounded-lg border border-slate-300 text-sm
                       focus:border-brand-500 focus:ring-2 focus:ring-brand-100 outline-none transition-all"
          />
        ) : (
          <button
            onClick={() => setSearchOpen(true)}
            className="p-2 rounded-lg text-slate-500 hover:bg-slate-100 transition-colors"
            aria-label="Search"
          >
            <Search className="w-5 h-5" />
          </button>
        )}
        {searchOpen && (
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-400 pointer-events-none" />
        )}
      </div>

      {/* Notification bell */}
      <div className="relative">
        <button
          onClick={() => setNotifOpen((v) => !v)}
          className="relative p-2 rounded-lg text-slate-500 hover:bg-slate-100 transition-colors"
          aria-label={`Notifications${openCount > 0 ? ` — ${openCount} open alerts` : ""}`}
        >
          <Bell className="w-5 h-5" />
          {openCount > 0 && (
            <span className="absolute top-1.5 right-1.5 w-2 h-2 bg-red-500 rounded-full ring-2 ring-white" />
          )}
        </button>

        {notifOpen && <NotificationPanel onClose={() => setNotifOpen(false)} />}
      </div>

      {/* Avatar */}
      {user && (
        <div className="w-8 h-8 rounded-full bg-brand-600 flex items-center justify-center text-white text-sm font-semibold flex-shrink-0 cursor-pointer">
          {(user.full_name ?? user.email).charAt(0).toUpperCase()}
        </div>
      )}
    </header>
  );
}
