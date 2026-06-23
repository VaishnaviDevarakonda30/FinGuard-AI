import { useState } from "react";
import {
  useListAlertsQuery, useGetAlertStatsQuery,
  useResolveAlertMutation, useMarkFalsePositiveMutation, useUpdateAlertMutation,
} from "@/store/api/alertsApi";
import type { Alert } from "@/types";
import RiskBadge from "@/components/ui/RiskBadge";
import Badge, { statusVariant } from "@/components/ui/Badge";
import Spinner from "@/components/ui/Spinner";
import Pagination from "@/components/ui/Pagination";
import Drawer from "@/components/ui/Drawer";
import Modal from "@/components/ui/Modal";
import EmptyState from "@/components/ui/EmptyState";
import { StatCard } from "@/components/ui/Card";
import { formatDateTime, cn } from "@/lib/utils";
import { ShieldAlert, Bell, CheckCircle2, Clock, Filter } from "lucide-react";
import toast from "react-hot-toast";

const SEVERITIES = ["critical", "high", "medium", "low"];
const STATUSES = ["open", "investigating", "resolved", "false_positive"];
const TYPES = ["fraud", "velocity", "geo_anomaly", "account_takeover", "data_breach"];

export default function AlertsPage() {
  const [page, setPage] = useState(1);
  const [severity, setSeverity] = useState("");
  const [status, setStatus] = useState("");
  const [alertType, setAlertType] = useState("");
  const [selected, setSelected] = useState<Alert | null>(null);
  const [resolveModal, setResolveModal] = useState<Alert | null>(null);
  const [resolveReason, setResolveReason] = useState("");

  const { data, isLoading, refetch } = useListAlertsQuery({
    page, page_size: 20, sort_by: "created_at", sort_order: "desc",
    severity: severity || undefined,
    status: status || undefined,
    alert_type: alertType || undefined,
  });
  const { data: stats } = useGetAlertStatsQuery({});
  const [resolveAlert, { isLoading: resolving }] = useResolveAlertMutation();
  const [markFP, { isLoading: markingFP }] = useMarkFalsePositiveMutation();
  const [updateAlert] = useUpdateAlertMutation();

  async function handleResolve() {
    if (!resolveModal || !resolveReason.trim()) return;
    try {
      await resolveAlert({ id: resolveModal.id, resolution_reason: resolveReason }).unwrap();
      toast.success("Alert resolved");
      setResolveModal(null);
      setResolveReason("");
      setSelected(null);
    } catch { toast.error("Failed to resolve alert"); }
  }

  async function handleFalsePositive(alert: Alert) {
    try {
      await markFP({ id: alert.id }).unwrap();
      toast.success("Marked as false positive");
      setSelected(null);
    } catch { toast.error("Failed to update alert"); }
  }

  async function handleStatusChange(alert: Alert, newStatus: string) {
    try {
      await updateAlert({ id: alert.id, status: newStatus }).unwrap();
      toast.success("Status updated");
    } catch { toast.error("Failed to update status"); }
  }

  return (
    <div className="space-y-6 max-w-7xl mx-auto">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Alerts</h1>
        <p className="text-sm text-slate-500 mt-0.5">Manage fraud alerts and case workflows</p>
      </div>

      {/* Stats */}
      {stats && (
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
          <StatCard label="Total Alerts" value={stats.total} icon={<Bell className="w-5 h-5" />} color="blue" />
          <StatCard label="Open" value={stats.by_status?.open ?? 0} icon={<ShieldAlert className="w-5 h-5" />} color="red" />
          <StatCard label="Investigating" value={stats.by_status?.investigating ?? 0} icon={<Clock className="w-5 h-5" />} color="amber" />
          <StatCard label="Resolved" value={stats.by_status?.resolved ?? 0} icon={<CheckCircle2 className="w-5 h-5" />} color="green" />
        </div>
      )}

      {/* Filters */}
      <div className="card p-3 flex flex-wrap gap-3 items-center">
        <Filter className="w-4 h-4 text-slate-400 flex-shrink-0" />
        <select className="input w-auto" value={severity} onChange={(e) => { setSeverity(e.target.value); setPage(1); }}>
          <option value="">All severities</option>
          {SEVERITIES.map((s) => <option key={s} value={s}>{s}</option>)}
        </select>
        <select className="input w-auto" value={status} onChange={(e) => { setStatus(e.target.value); setPage(1); }}>
          <option value="">All statuses</option>
          {STATUSES.map((s) => <option key={s} value={s}>{s.replace("_", " ")}</option>)}
        </select>
        <select className="input w-auto" value={alertType} onChange={(e) => { setAlertType(e.target.value); setPage(1); }}>
          <option value="">All types</option>
          {TYPES.map((t) => <option key={t} value={t}>{t.replace("_", " ")}</option>)}
        </select>
        <button onClick={() => refetch()} className="btn-secondary ml-auto text-sm">Refresh</button>
      </div>

      {/* Table */}
      <div className="card overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-slate-100 bg-slate-50">
                {["Created", "Type", "Severity", "Status", "ML Score", "Rule", "Actions"].map((h) => (
                  <th key={h} className="px-4 py-3 text-left text-xs font-semibold text-slate-500 uppercase tracking-wider whitespace-nowrap">{h}</th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {isLoading ? (
                <tr><td colSpan={7} className="py-16 text-center"><Spinner size="lg" /></td></tr>
              ) : !data?.items.length ? (
                <tr><td colSpan={7}>
                  <EmptyState icon={<CheckCircle2 className="w-10 h-10" />} title="No alerts found" description="Try adjusting your filters" />
                </td></tr>
              ) : (
                data.items.map((alert) => (
                  <tr key={alert.id} className="hover:bg-slate-50 cursor-pointer transition-colors" onClick={() => setSelected(alert)}>
                    <td className="px-4 py-3 text-slate-500 whitespace-nowrap text-xs">{formatDateTime(alert.created_at)}</td>
                    <td className="px-4 py-3 font-medium text-slate-800 capitalize">{alert.alert_type.replace("_", " ")}</td>
                    <td className="px-4 py-3"><RiskBadge level={alert.severity} size="sm" /></td>
                    <td className="px-4 py-3"><Badge variant={statusVariant(alert.status)}>{alert.status.replace("_", " ")}</Badge></td>
                    <td className="px-4 py-3 font-mono text-slate-700">{alert.ml_score != null ? `${(alert.ml_score * 100).toFixed(1)}%` : "—"}</td>
                    <td className="px-4 py-3 text-xs text-slate-400 max-w-[120px] truncate">{alert.rule_triggered ?? "—"}</td>
                    <td className="px-4 py-3" onClick={(e) => e.stopPropagation()}>
                      {alert.status === "open" || alert.status === "investigating" ? (
                        <div className="flex gap-1.5">
                          <button
                            className="text-xs text-emerald-600 hover:underline"
                            onClick={() => { setResolveModal(alert); }}
                          >Resolve</button>
                          <span className="text-slate-300">·</span>
                          <button
                            className="text-xs text-slate-500 hover:underline"
                            onClick={() => handleFalsePositive(alert)}
                            disabled={markingFP}
                          >False+</button>
                        </div>
                      ) : (
                        <span className="text-xs text-slate-400">Closed</span>
                      )}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
        {data && data.meta.total_pages > 1 && (
          <div className="flex items-center justify-between px-4 py-3 border-t border-slate-100">
            <p className="text-xs text-slate-500">{data.meta.total} total alerts</p>
            <Pagination page={page} totalPages={data.meta.total_pages} onPageChange={setPage} />
          </div>
        )}
      </div>

      {/* Detail Drawer */}
      <Drawer open={!!selected} onClose={() => setSelected(null)} title="Alert Detail">
        {selected && (
          <div className="space-y-5">
            <div className="flex items-center gap-3">
              <RiskBadge level={selected.severity} />
              <Badge variant={statusVariant(selected.status)}>{selected.status.replace("_", " ")}</Badge>
            </div>
            <dl className="divide-y divide-slate-100">
              {([
                ["Alert ID", <span className="font-mono text-xs">{selected.id}</span>],
                ["Type", selected.alert_type.replace("_", " ")],
                ["Created", formatDateTime(selected.created_at)],
                ["ML Score", selected.ml_score != null ? `${(selected.ml_score * 100).toFixed(1)}%` : "—"],
                ["Model", selected.model_version ?? "—"],
                ["Rule triggered", selected.rule_triggered ?? "—"],
                ["Transaction ID", selected.transaction_id ? <span className="font-mono text-xs">{selected.transaction_id}</span> : "—"],
                ["Resolved at", selected.resolved_at ? formatDateTime(selected.resolved_at) : "—"],
                ["Resolution", selected.resolution_reason ?? "—"],
              ] as [string, React.ReactNode][]).map(([label, val]) => (
                <div key={label} className="flex justify-between items-center py-2.5 gap-4">
                  <dt className="text-xs font-medium text-slate-500 flex-shrink-0">{label}</dt>
                  <dd className="text-sm text-slate-800 text-right">{val}</dd>
                </div>
              ))}
            </dl>
            {selected.notes && (
              <div className="bg-slate-50 rounded-lg p-3 text-sm text-slate-600">{selected.notes}</div>
            )}
            {(selected.status === "open" || selected.status === "investigating") && (
              <div className="flex gap-2">
                <button className="btn-primary flex-1 justify-center" onClick={() => setResolveModal(selected)}>Resolve</button>
                <button className="btn-secondary flex-1 justify-center" onClick={() => handleFalsePositive(selected)} disabled={markingFP}>False Positive</button>
              </div>
            )}
            {selected.status === "open" && (
              <button
                className="btn-secondary w-full justify-center"
                onClick={() => handleStatusChange(selected, "investigating")}
              >
                Mark as Investigating
              </button>
            )}
          </div>
        )}
      </Drawer>

      {/* Resolve Modal */}
      <Modal
        open={!!resolveModal}
        onClose={() => { setResolveModal(null); setResolveReason(""); }}
        title="Resolve Alert"
        footer={
          <>
            <button className="btn-secondary" onClick={() => setResolveModal(null)}>Cancel</button>
            <button className="btn-primary" onClick={handleResolve} disabled={resolving || !resolveReason.trim()}>
              {resolving ? <Spinner size="sm" /> : "Confirm Resolve"}
            </button>
          </>
        }
      >
        <div className="space-y-3">
          <p className="text-sm text-slate-600">Provide a resolution reason for audit trail.</p>
          <div>
            <label className="label">Resolution reason *</label>
            <textarea
              className="input min-h-[80px] resize-none"
              placeholder="e.g. Confirmed fraud, customer notified…"
              value={resolveReason}
              onChange={(e) => setResolveReason(e.target.value)}
            />
          </div>
        </div>
      </Modal>
    </div>
  );
}
