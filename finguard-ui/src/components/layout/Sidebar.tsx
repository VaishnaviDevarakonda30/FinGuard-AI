import { NavLink, useNavigate } from "react-router-dom";
import {
  LayoutDashboard,
  ArrowLeftRight,
  Bell,
  CreditCard,
  Cpu,
  BarChart2,
  FileText,
  ShieldCheck,
  LogOut,
  X,
  ChevronRight,
  Settings,
} from "lucide-react";
import { cn } from "@/lib/utils";
import { useAppDispatch, useAppSelector } from "@/store";
import { logoutThunk } from "@/store/authSlice";
import toast from "react-hot-toast";

interface NavItem {
  label: string;
  to: string;
  icon: React.ElementType;
  badge?: number;
  roles?: string[];
}

const NAV_ITEMS: NavItem[] = [
  { label: "Dashboard",    to: "/dashboard",    icon: LayoutDashboard },
  { label: "Transactions", to: "/transactions", icon: ArrowLeftRight },
  { label: "Alerts",       to: "/alerts",       icon: Bell },
  { label: "Accounts",     to: "/accounts",     icon: CreditCard },
  { label: "Prediction",   to: "/prediction",   icon: Cpu },
  { label: "Analytics",    to: "/analytics",    icon: BarChart2 },
  { label: "Reports",      to: "/reports",      icon: FileText },
  { label: "Settings",     to: "/settings",     icon: Settings },
];

interface SidebarProps {
  open: boolean;
  onClose: () => void;
}

export default function Sidebar({ open, onClose }: SidebarProps) {
  const dispatch = useAppDispatch();
  const navigate = useNavigate();
  const { user } = useAppSelector((s) => s.auth);

  async function handleLogout() {
    await dispatch(logoutThunk());
    toast.success("Signed out");
    navigate("/login");
  }

  return (
    <aside
      className={cn(
        // Base styles
        "fixed inset-y-0 left-0 z-30 flex flex-col w-64 bg-slate-900 text-white",
        "transition-transform duration-300 ease-in-out",
        // Desktop: always visible
        "lg:static lg:translate-x-0",
        // Mobile: slide in/out
        open ? "translate-x-0" : "-translate-x-full"
      )}
      aria-label="Sidebar navigation"
    >
      {/* Logo */}
      <div className="flex items-center justify-between h-16 px-5 border-b border-slate-700/60 flex-shrink-0">
        <div className="flex items-center gap-3">
          <div className="w-8 h-8 bg-brand-600 rounded-lg flex items-center justify-center">
            <ShieldCheck className="w-4.5 h-4.5 text-white" strokeWidth={2.5} />
          </div>
          <span className="font-bold text-base tracking-tight">FinGuard AI</span>
        </div>
        <button
          onClick={onClose}
          className="lg:hidden p-1 rounded-md text-slate-400 hover:text-white hover:bg-slate-700 transition-colors"
          aria-label="Close sidebar"
        >
          <X className="w-5 h-5" />
        </button>
      </div>

      {/* Nav items */}
      <nav className="flex-1 overflow-y-auto py-4 px-3 space-y-0.5">
        {NAV_ITEMS.map((item) => (
          <SidebarNavLink key={item.to} item={item} onNavigate={onClose} />
        ))}
      </nav>

      {/* User footer */}
      <div className="border-t border-slate-700/60 p-3 flex-shrink-0">
        {user && (
          <div className="flex items-center gap-3 px-2 py-2 mb-1">
            <div className="w-8 h-8 rounded-full bg-brand-600 flex items-center justify-center text-xs font-semibold flex-shrink-0">
              {(user.full_name ?? user.email).charAt(0).toUpperCase()}
            </div>
            <div className="min-w-0 flex-1">
              <p className="text-sm font-medium text-white truncate">
                {user.full_name ?? user.email}
              </p>
              <p className="text-xs text-slate-400 capitalize">{user.role}</p>
            </div>
          </div>
        )}
        <button
          onClick={handleLogout}
          className="w-full flex items-center gap-3 px-3 py-2 rounded-lg text-slate-400 hover:text-white hover:bg-slate-700/70 text-sm transition-colors"
        >
          <LogOut className="w-4 h-4 flex-shrink-0" />
          Sign out
        </button>
      </div>
    </aside>
  );
}

function SidebarNavLink({
  item,
  onNavigate,
}: {
  item: NavItem;
  onNavigate: () => void;
}) {
  const Icon = item.icon;

  return (
    <NavLink
      to={item.to}
      onClick={onNavigate}
      className={({ isActive }) =>
        cn(
          "group flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-all",
          isActive
            ? "bg-brand-600 text-white shadow-sm"
            : "text-slate-400 hover:text-white hover:bg-slate-700/60"
        )
      }
    >
      {({ isActive }) => (
        <>
          <Icon
            className={cn("w-4.5 h-4.5 flex-shrink-0 transition-colors", !isActive && "group-hover:text-white")}
          />
          <span className="flex-1">{item.label}</span>
          {item.badge != null && item.badge > 0 && (
            <span className="inline-flex items-center justify-center w-5 h-5 rounded-full bg-red-500 text-white text-xs font-bold">
              {item.badge > 99 ? "99+" : item.badge}
            </span>
          )}
          {isActive && <ChevronRight className="w-3.5 h-3.5 opacity-60" />}
        </>
      )}
    </NavLink>
  );
}
