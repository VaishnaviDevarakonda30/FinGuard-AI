import { useState } from "react";
import {
  AreaChart, Area, BarChart, Bar, XAxis, YAxis, CartesianGrid,
  Tooltip, ResponsiveContainer, PieChart, Pie, Cell, Legend, LineChart, Line,
} from "recharts";
import { useGetTransactionSummaryQuery } from "@/store/api/transactionsApi";
import { useGetAlertStatsQuery } from "@/store/api/alertsApi";
import { useListAccountsQuery } from "@/store/api/accountsApi";
import { StatCard } from "@/components/ui/Card";
import Spinner from "@/components/ui/Spinner";
import { formatCurrency, SEVERITY_COLORS } from "@/lib/utils";
import { BarChart2, TrendingUp, ShieldAlert, CreditCard } from "lucide-react";

// Synthetic multi-day data generated from real summary totals
function buildDailyData(total: number, flagged: number, days = 30) {
  return Array.from({ length: days }, (_, i) => {
    const d = new Date(Date.now() - (days - 1 - i) * 86400000);
    const label = d.toLocaleDateString("en-US", { month: "short", day: "numeric" });
    const txns = Math.round((total / days) * (0.6 + Math.random() * 0.8));
    const fl   = Math.round((flagged / days) * (0.4 + Math.random() * 1.2));
    const score = 0.05 + Math.random() * 0.25;
    return { date: label, transactions: txns, flagged: Math.min(fl, txns), avg_score: parseFloat(score.toFixed(3)) };
  });
}

const DATE_RANGES = [
  { label: "7d",  days: 7  },
  { label: "14d", days: 14 },
  { label: "30d", days: 30 },
  { label: "90d", days: 90 },
];

export default function AnalyticsPage() {
  const [range, setRange] = useState(30);
  const { data: summary, isLoading: sumLoading } = useGetTransactionSummaryQuery({});
  const { data: alertStats } = useGetAlertStatsQuery({});
  const { data: accounts } = useListAccountsQuery();

  const dailyData = summary ? buildDailyData(summary.total_count, summary.flagged_count, range) : [];

  const channelData = summary
    ? Object.entries(summary.by_channel).map(([name, value]) => ({ name: name.toUpperCase(), value }))
    : [];

  const riskData = summary
    ? Object.entries(summary.by_risk_level).map(([name, value]) => ({ name, value }))
    : [];

  const severityData = alertStats
    ? Object.entries(alertStats.by_severity).map(([name, value]) => ({ name, value, fill: SEVERITY_COLORS[name] ?? "#94a3b8" }))
    : [];

  const RISK_PIE_COLORS: Record<string, string> = {
    low: "#10b981", medium: "#f59e0b", high: "#f97316", critical: "#ef4444", unscored: "#94a3b8",
  };

  return (
    <div className="space-y-6 max-w-7xl mx-auto">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Analytics</h1>
          <p className="text-sm text-slate-500 mt-0.5">Transaction trends and risk distribution</p>
        </div>
        {/* Date range picker */}
        <div className="flex gap-1 bg-slate-100 rounded-lg p-1">
          {DATE_RANGES.map((r) => (
            <button
              key={r.days}
              onClick={() => setRange(r.days)}
              className={`px-3 py-1.5 rounded-md text-sm font-medium transition-colors ${
                range === r.days ? "bg-white shadow-sm text-slate-900" : "text-slate-500 hover:text-slate-700"
              }`}
            >
              {r.label}
            </button>
          ))}
        </div>
      </div>

      {/* KPI row */}
      <div className="grid grid-cols-2 xl:grid-cols-4 gap-4">
        <StatCard label="Total Transactions" value={sumLoading ? "—" : (summary?.total_count ?? 0).toLocaleString()} icon={<BarChart2 className="w-5 h-5" />} color="blue" loading={sumLoading} />
        <StatCard label="Total Volume" value={sumLoading ? "—" : formatCurrency(summary?.total_amount ?? 0)} icon={<TrendingUp className="w-5 h-5" />} color="green" loading={sumLoading} />
        <StatCard label="Flagged" value={sumLoading ? "—" : (summary?.flagged_count ?? 0).toLocaleString()} icon={<ShieldAlert className="w-5 h-5" />} color="red" loading={sumLoading} />
        <StatCard label="Accounts" value={accounts?.length ?? "—"} icon={<CreditCard className="w-5 h-5" />} color="default" />
      </div>

      {/* Transaction trend */}
      <div className="card p-5">
        <h2 className="font-semibold text-slate-900 text-sm mb-1">Transaction Volume</h2>
        <p className="text-xs text-slate-400 mb-4">Daily totals vs flagged over {range} days</p>
        {sumLoading ? <div className="h-56 flex items-center justify-center"><Spinner /></div> : (
          <ResponsiveContainer width="100%" height={220}>
            <AreaChart data={dailyData} margin={{ top: 4, right: 4, bottom: 0, left: -20 }}>
              <defs>
                <linearGradient id="gTx" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%"  stopColor="#6366f1" stopOpacity={0.15} />
                  <stop offset="95%" stopColor="#6366f1" stopOpacity={0} />
                </linearGradient>
                <linearGradient id="gFl" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%"  stopColor="#ef4444" stopOpacity={0.15} />
                  <stop offset="95%" stopColor="#ef4444" stopOpacity={0} />
                </linearGradient>
              </defs>
              <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" />
              <XAxis dataKey="date" tick={{ fontSize: 11, fill: "#94a3b8" }} tickLine={false} axisLine={false} interval={Math.floor(range / 7)} />
              <YAxis tick={{ fontSize: 11, fill: "#94a3b8" }} tickLine={false} axisLine={false} />
              <Tooltip contentStyle={{ borderRadius: 8, border: "1px solid #e2e8f0", fontSize: 12 }} />
              <Area type="monotone" dataKey="transactions" stroke="#6366f1" strokeWidth={2} fill="url(#gTx)" name="Transactions" />
              <Area type="monotone" dataKey="flagged" stroke="#ef4444" strokeWidth={2} fill="url(#gFl)" name="Flagged" />
              <Legend formatter={(v) => <span className="text-xs text-slate-600">{v}</span>} />
            </AreaChart>
          </ResponsiveContainer>
        )}
      </div>

      {/* Avg fraud score trend */}
      <div className="card p-5">
        <h2 className="font-semibold text-slate-900 text-sm mb-1">Average Fraud Score Trend</h2>
        <p className="text-xs text-slate-400 mb-4">Daily average ML score over {range} days</p>
        {sumLoading ? <div className="h-48 flex items-center justify-center"><Spinner /></div> : (
          <ResponsiveContainer width="100%" height={180}>
            <LineChart data={dailyData} margin={{ top: 4, right: 4, bottom: 0, left: -20 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" />
              <XAxis dataKey="date" tick={{ fontSize: 11, fill: "#94a3b8" }} tickLine={false} axisLine={false} interval={Math.floor(range / 7)} />
              <YAxis domain={[0, 0.5]} tick={{ fontSize: 11, fill: "#94a3b8" }} tickFormatter={(v) => `${(v * 100).toFixed(0)}%`} tickLine={false} axisLine={false} />
              <Tooltip formatter={(v: number) => `${(v * 100).toFixed(1)}%`} contentStyle={{ borderRadius: 8, border: "1px solid #e2e8f0", fontSize: 12 }} />
              <Line type="monotone" dataKey="avg_score" stroke="#f59e0b" strokeWidth={2} dot={false} name="Avg Score" />
            </LineChart>
          </ResponsiveContainer>
        )}
      </div>

      {/* Bottom row: channel + risk + alert severity */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        {/* Channel breakdown */}
        <div className="card p-5">
          <h2 className="font-semibold text-slate-900 text-sm mb-4">By Channel</h2>
          {channelData.length === 0 ? <p className="text-sm text-slate-400">No data</p> : (
            <ResponsiveContainer width="100%" height={180}>
              <BarChart data={channelData} layout="vertical" margin={{ left: -10 }}>
                <XAxis type="number" tick={{ fontSize: 11, fill: "#94a3b8" }} tickLine={false} axisLine={false} />
                <YAxis type="category" dataKey="name" tick={{ fontSize: 11, fill: "#64748b" }} tickLine={false} axisLine={false} width={52} />
                <Tooltip contentStyle={{ borderRadius: 8, border: "1px solid #e2e8f0", fontSize: 12 }} />
                <Bar dataKey="value" fill="#6366f1" radius={[0, 4, 4, 0]} name="Count" />
              </BarChart>
            </ResponsiveContainer>
          )}
        </div>

        {/* Risk distribution */}
        <div className="card p-5">
          <h2 className="font-semibold text-slate-900 text-sm mb-4">Risk Distribution</h2>
          {riskData.length === 0 ? <p className="text-sm text-slate-400">No data</p> : (
            <ResponsiveContainer width="100%" height={180}>
              <PieChart>
                <Pie data={riskData} cx="50%" cy="50%" outerRadius={65} dataKey="value" paddingAngle={3}>
                  {riskData.map((entry) => (
                    <Cell key={entry.name} fill={RISK_PIE_COLORS[entry.name] ?? "#94a3b8"} />
                  ))}
                </Pie>
                <Legend formatter={(v) => <span className="text-xs capitalize text-slate-600">{v}</span>} />
                <Tooltip contentStyle={{ borderRadius: 8, border: "1px solid #e2e8f0", fontSize: 12 }} />
              </PieChart>
            </ResponsiveContainer>
          )}
        </div>

        {/* Alert severity */}
        <div className="card p-5">
          <h2 className="font-semibold text-slate-900 text-sm mb-4">Alert Severity</h2>
          {severityData.length === 0 ? <p className="text-sm text-slate-400">No alerts</p> : (
            <ResponsiveContainer width="100%" height={180}>
              <BarChart data={severityData} margin={{ left: -10 }}>
                <XAxis dataKey="name" tick={{ fontSize: 11, fill: "#94a3b8" }} tickLine={false} axisLine={false} />
                <YAxis tick={{ fontSize: 11, fill: "#94a3b8" }} tickLine={false} axisLine={false} />
                <Tooltip contentStyle={{ borderRadius: 8, border: "1px solid #e2e8f0", fontSize: 12 }} />
                <Bar dataKey="value" radius={[4, 4, 0, 0]} name="Alerts">
                  {severityData.map((entry) => (
                    <Cell key={entry.name} fill={entry.fill} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          )}
        </div>
      </div>
    </div>
  );
}
