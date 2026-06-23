import { useEffect, useRef } from "react";
import { Link } from "react-router-dom";
import { AlertTriangle, CheckCircle2, Info, X } from "lucide-react";
import { useListAlertsQuery } from "@/store/api/alertsApi";
import { formatDateTime } from "@/lib/utils";
import type { Alert } from "@/types";

const SEVERITY_ICON = {
  critical: <AlertTriangle className="w-4 h-4 text-red-500" />,
  high:     <AlertTriangle className="w-4 h-4 text-orange-500" />,
  medium:   <Info className="w-4 h-4 text-amber-500" />,
  low:      <CheckCircle2 className="w-4 h-4 text-emerald-500" />,
};

interface Props { onClose: () => void; }

export default function NotificationPanel({ onClose }: Props) {
  const ref = useRef<HTMLDivElement>(null);
  const { data } = useListAlertsQuery({ status: "open", page_size: 8, sort_by: "created_at", sort_order: "desc" });

  // Close on outside click
  useEffect(() => {
    function handler(e: MouseEvent) {
      if (ref.current && !ref.current.contains(e.target as Node)) onClose();
    }
    document.addEventListener("mousedown", handler);
    return () => document.removeEventListener("mousedown", handler);
  }, [onClose]);

  const alerts = data?.items ?? [];

  return (
    <div
      ref={ref}
      className="absolute right-0 top-full mt-2 w-80 bg-white rounded-xl shadow-xl border border-slate-200 z-50 animate-fade-in overflow-hidden"
      role="dialog"
      aria-label="Notifications"
    >
      <div className="flex items-center justify-between px-4 py-3 border-b border-slate-100">
        <h3 className="font-semibold text-sm text-slate-800">Open Alerts</h3>
        <div className="flex items-center gap-2">
          {alerts.length > 0 && (
            <span className="px-1.5 py-0.5 bg-red-100 text-red-600 text-xs font-semibold rounded">
              {data?.meta.total ?? 0}
            </span>
          )}
          <button onClick={onClose} className="text-slate-400 hover:text-slate-600">
            <X className="w-4 h-4" />
          </button>
        </div>
      </div>

      <div className="divide-y divide-slate-100 max-h-72 overflow-y-auto">
        {alerts.length === 0 ? (
          <div className="px-4 py-8 text-center text-slate-400 text-sm">
            <CheckCircle2 className="w-8 h-8 mx-auto mb-2 text-emerald-300" />
            All clear — no open alerts
          </div>
        ) : (
          alerts.map((alert: Alert) => (
            <div key={alert.id} className="px-4 py-3 hover:bg-slate-50 transition-colors">
              <div className="flex items-start gap-3">
                <div className="mt-0.5 flex-shrink-0">
                  {SEVERITY_ICON[alert.severity]}
                </div>
                <div className="min-w-0 flex-1">
                  <p className="text-sm font-medium text-slate-800 capitalize">
                    {alert.alert_type.replace("_", " ")} — {alert.severity}
                  </p>
                  <p className="text-xs text-slate-500 mt-0.5">
                    {formatDateTime(alert.created_at)}
                  </p>
                </div>
              </div>
            </div>
          ))
        )}
      </div>

      <div className="px-4 py-2.5 border-t border-slate-100 bg-slate-50">
        <Link
          to="/alerts"
          onClick={onClose}
          className="text-sm text-brand-600 font-medium hover:underline"
        >
          View all alerts →
        </Link>
      </div>
    </div>
  );
}
