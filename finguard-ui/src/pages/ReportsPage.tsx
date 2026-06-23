import { useState } from "react";
import { FileText, Download, FileSpreadsheet, File, Clock, CheckCircle2 } from "lucide-react";
import { Card } from "@/components/ui/Card";
import Spinner from "@/components/ui/Spinner";
import Badge from "@/components/ui/Badge";
import { useListAccountsQuery } from "@/store/api/accountsApi";
import apiClient from "@/lib/axios";
import toast from "react-hot-toast";
import { formatDateTime } from "@/lib/utils";

interface ReportConfig {
  format: "csv" | "pdf";
  account_id: string;
  date_from: string;
  date_to: string;
  risk_level: string;
  is_flagged: string;
}

interface ReportHistoryItem {
  id: string;
  format: "csv" | "pdf";
  date_range: string;
  records: string;
  generated_at: string;
  status: "ready" | "generating";
}

export default function ReportsPage() {
  const { data: accounts } = useListAccountsQuery();
  const [loading, setLoading] = useState(false);
  const [config, setConfig] = useState<ReportConfig>({
    format: "pdf",
    account_id: "",
    date_from: "",
    date_to: "",
    risk_level: "",
    is_flagged: "",
  });
  const [history, setHistory] = useState<ReportHistoryItem[]>([]);

  function set<K extends keyof ReportConfig>(key: K, val: ReportConfig[K]) {
    setConfig((c) => ({ ...c, [key]: val }));
  }

  async function handleGenerate() {
    setLoading(true);
    try {
      const params: Record<string, string> = { format: config.format };
      if (config.account_id) params.account_id = config.account_id;
      if (config.date_from)  params.date_from = new Date(config.date_from).toISOString();
      if (config.date_to)    params.date_to = new Date(config.date_to).toISOString();
      if (config.risk_level) params.risk_level = config.risk_level;
      if (config.is_flagged) params.is_flagged = config.is_flagged;

      const qs = new URLSearchParams(params).toString();
      const resp = await apiClient.get(`/transactions/export?${qs}`, { responseType: "blob" });
      const blob = new Blob([resp.data]);
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `finguard-report-${Date.now()}.${config.format}`;
      a.click();
      URL.revokeObjectURL(url);

      const item: ReportHistoryItem = {
        id: String(Date.now()),
        format: config.format,
        date_range: config.date_from && config.date_to
          ? `${config.date_from} → ${config.date_to}`
          : "All time",
        records: "Exported",
        generated_at: new Date().toISOString(),
        status: "ready",
      };
      setHistory((h) => [item, ...h]);
      toast.success(`${config.format.toUpperCase()} report downloaded`);
    } catch {
      toast.error("Failed to generate report");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="space-y-6 max-w-5xl mx-auto">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Reports</h1>
        <p className="text-sm text-slate-500 mt-0.5">Export transaction data as PDF or CSV</p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Builder */}
        <Card padding="lg">
          <div className="flex items-center gap-2 mb-5">
            <FileText className="w-5 h-5 text-brand-500" />
            <h2 className="font-semibold text-slate-900">Report Builder</h2>
          </div>

          <div className="space-y-4">
            {/* Format selector */}
            <div>
              <label className="label">Report format</label>
              <div className="grid grid-cols-2 gap-3">
                {(["pdf", "csv"] as const).map((f) => (
                  <button
                    key={f}
                    onClick={() => set("format", f)}
                    className={`flex flex-col items-center gap-2 p-4 rounded-xl border-2 transition-all ${
                      config.format === f
                        ? "border-brand-500 bg-brand-50"
                        : "border-slate-200 hover:border-slate-300"
                    }`}
                  >
                    {f === "pdf"
                      ? <File className={`w-7 h-7 ${config.format === f ? "text-brand-600" : "text-slate-400"}`} />
                      : <FileSpreadsheet className={`w-7 h-7 ${config.format === f ? "text-brand-600" : "text-slate-400"}`} />
                    }
                    <span className={`text-sm font-semibold uppercase ${config.format === f ? "text-brand-700" : "text-slate-500"}`}>
                      {f}
                    </span>
                  </button>
                ))}
              </div>
            </div>

            {/* Account filter */}
            <div>
              <label className="label">Account (optional)</label>
              <select className="input" value={config.account_id} onChange={(e) => set("account_id", e.target.value)}>
                <option value="">All accounts</option>
                {accounts?.map((a) => (
                  <option key={a.id} value={a.id}>{a.institution} — {a.account_type}</option>
                ))}
              </select>
            </div>

            {/* Date range */}
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="label">From date</label>
                <input type="date" className="input" value={config.date_from} onChange={(e) => set("date_from", e.target.value)} />
              </div>
              <div>
                <label className="label">To date</label>
                <input type="date" className="input" value={config.date_to} onChange={(e) => set("date_to", e.target.value)} />
              </div>
            </div>

            {/* Risk filter */}
            <div>
              <label className="label">Risk level (optional)</label>
              <select className="input" value={config.risk_level} onChange={(e) => set("risk_level", e.target.value)}>
                <option value="">All risk levels</option>
                {["low", "medium", "high", "critical"].map((r) => (
                  <option key={r} value={r}>{r}</option>
                ))}
              </select>
            </div>

            {/* Flagged filter */}
            <div>
              <label className="label">Flagged status</label>
              <select className="input" value={config.is_flagged} onChange={(e) => set("is_flagged", e.target.value)}>
                <option value="">All transactions</option>
                <option value="true">Flagged only</option>
                <option value="false">Not flagged</option>
              </select>
            </div>

            <button
              onClick={handleGenerate}
              disabled={loading}
              className="btn-primary w-full justify-center py-3 text-sm"
            >
              {loading
                ? <><Spinner size="sm" /> Generating…</>
                : <><Download className="w-4 h-4" /> Generate &amp; Download {config.format.toUpperCase()}</>
              }
            </button>
          </div>
        </Card>

        {/* Report history + info */}
        <div className="space-y-4">
          {/* Report types info */}
          <Card padding="md">
            <h3 className="font-semibold text-sm text-slate-800 mb-3">Available Report Types</h3>
            <div className="space-y-3">
              {[
                { icon: <File className="w-5 h-5 text-red-500" />, title: "PDF Report", desc: "Formatted transaction report with branding, suitable for compliance and audits. Up to 500 rows." },
                { icon: <FileSpreadsheet className="w-5 h-5 text-emerald-600" />, title: "CSV Export", desc: "Raw transaction data for Excel, BI tools, or further analysis. Up to 10,000 rows." },
              ].map((item) => (
                <div key={item.title} className="flex items-start gap-3">
                  <div className="mt-0.5 flex-shrink-0">{item.icon}</div>
                  <div>
                    <p className="text-sm font-medium text-slate-800">{item.title}</p>
                    <p className="text-xs text-slate-400 mt-0.5">{item.desc}</p>
                  </div>
                </div>
              ))}
            </div>
          </Card>

          {/* Session history */}
          <Card padding="md">
            <h3 className="font-semibold text-sm text-slate-800 mb-3 flex items-center gap-2">
              <Clock className="w-4 h-4 text-slate-400" /> This Session
            </h3>
            {history.length === 0 ? (
              <div className="flex flex-col items-center py-8 text-slate-400">
                <FileText className="w-8 h-8 mb-2 text-slate-200" />
                <p className="text-sm">No reports generated yet</p>
              </div>
            ) : (
              <div className="divide-y divide-slate-100">
                {history.map((item) => (
                  <div key={item.id} className="flex items-center gap-3 py-3">
                    <CheckCircle2 className="w-4 h-4 text-emerald-500 flex-shrink-0" />
                    <div className="min-w-0 flex-1">
                      <p className="text-sm font-medium text-slate-800">{item.format.toUpperCase()} Report</p>
                      <p className="text-xs text-slate-400">{item.date_range}</p>
                      <p className="text-xs text-slate-400">{formatDateTime(item.generated_at)}</p>
                    </div>
                    <Badge variant="success">Downloaded</Badge>
                  </div>
                ))}
              </div>
            )}
          </Card>
        </div>
      </div>
    </div>
  );
}
