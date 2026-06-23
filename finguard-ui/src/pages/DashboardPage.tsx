import { Link } from "react-router-dom";
import {
  ArrowLeftRight, AlertTriangle, ShieldAlert, TrendingUp,
  ArrowRight, CheckCircle2, Clock, XCircle,
} from "lucide-react";
import {
  AreaChart, Area, XAxis, YAxis, CartesianGrid, Tooltip,
  ResponsiveContainer, PieChart, Pie, Cell, Legend,
} from "recharts";

import { useGetTransactionSummaryQuery, useGetTransactionTrendsQuery } from "@/store/api/transactionsApi";
import { useGetAlertStatsQuery, useListAlertsQuery } from "@/store/api/alertsApi";
import { useListAccountsQuery } from "@/store/api/accountsApi";
import { StatCard } from "@/components/ui/Card";
import RiskBadge from "@/components/ui/RiskBadge";
import Badge, { statusVariant } from "@/components/ui/Badge";
import Spinner from "@/components/ui/Spinner";
import { formatCurrency, formatDateTime, SEVERITY_COLORS } from "@/lib/utils";

export default function DashboardPage() {
  const { data: summary, isLoading: sumLoading } = useGetTransactionSummaryQuery({});
  const { data: alertStats, isLoading: alertLoading } = useGetAlertStatsQuery({});
  const { data: recentAlerts } = useListAlertsQuery({ page_size: 5, sort_order: "desc", sort_by: "created_at" });
  const { data: accounts } = useListAccountsQuery();
  const { data: trendsData } = useGetTransactionTrendsQuery({ days: 14 });

  const trendData = (trendsData?.points ?? []).map((p) => ({
    date: new Date(p.date).toLocaleDateString("en-US", { month: "short", day: "numeric" }),
    transactions: p.transactions,
    flagged: p.flagged,
  }));

  const severityData = alertStats
    ? Object.entries(alertStats.by_severity).map(([name, value]) => ({ name, value }))
    : [];

  return (
    <div className="space-y-6 max-w-7xl mx-auto">
      {/* Page header */}
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Dashboard</h1>
        <p className="text-sm text-slate-500 mt-0.5">Real-time fraud monitoring overview</p>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <StatCard
          label="Total Transactions"
          value={sumLoading ? "—" : (summary?.total_count ?? 0).toLocaleString()}
          sub={summary ? `${formatCurrency(summary.total_amount)} total volume` : undefined}
          icon={<ArrowLeftRight className="w-5 h-5" />}
          color="blue"
          loading={sumLoading}
        />
        <StatCard
          label="Flagged Transactions"
          value={sumLoading ? "—" : (summary?.flagged_count ?? 0).toLocaleString()}
          sub={summary ? `${formatCurrency(summary.flagged_amount)} at risk` : undefined}
          icon={<ShieldAlert className="w-5 h-5" />}
          color="red"
          loading={sumLoading}
        />
        <StatCard
          label="Open Alerts"
          value={alertLoading ? "—" : ((alertStats?.by_status?.open ?? 0) + (alertStats?.by_status?.investigating ?? 0)).toLocaleString()}
          sub={alertStats ? `${alertStats.total} total alerts` : undefined}
          icon={<AlertTriangle className="w-5 h-5" />}
          color="amber"
          loading={alertLoading}
        />
        <StatCard
          label="Avg Fraud Score"
          value={sumLoading ? "—" : summary?.avg_fraud_score != null ? `${(summary.avg_fraud_score * 100).toFixed(1)}%` : "N/A"}
          sub={accounts ? `${accounts.length} linked account${accounts.length !== 1 ? "s" : ""}` : undefined}
          icon={<TrendingUp className="w-5 h-5" />}
          color="green"
          loading={sumLoading}
        />
      </div>

      {/* Charts row */}
      <div className="grid grid-cols-1 xl:grid-cols-3 gap-4">
        {/* Trend chart */}
        <div className="card p-5 xl:col-span-2">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h2 className="font-semibold text-slate-900 text-sm">Transaction Trend</h2>
              <p className="text-xs text-slate-400">Last 14 days</p>
            </div>
            <Link to="/analytics" className="text-xs text-brand-600 hover:underline flex items-center gap-1">
              Full analytics <ArrowRight className="w-3 h-3" />
            </Link>
          </div>
          {sumLoading ? (
            <div className="h-48 flex items-center justify-center"><Spinner /></div>
          ) : (
            <ResponsiveContainer width="100%" height={200}>
              <AreaChart data={trendData} margin={{ top: 4, right: 4, bottom: 0, left: -20 }}>
                <defs>
                  <linearGradient id="gradTx" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%"  stopColor="#6366f1" stopOpacity={0.15} />
                    <stop offset="95%" stopColor="#6366f1" stopOpacity={0} />
                  </linearGradient>
                  <linearGradient id="gradFl" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%"  stopColor="#ef4444" stopOpacity={0.15} />
                    <stop offset="95%" stopColor="#ef4444" stopOpacity={0} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" />
                <XAxis dataKey="date" tick={{ fontSize: 11, fill: "#94a3b8" }} tickLine={false} axisLine={false} />
                <YAxis tick={{ fontSize: 11, fill: "#94a3b8" }} tickLine={false} axisLine={false} />
                <Tooltip
                  contentStyle={{ borderRadius: 8, border: "1px solid #e2e8f0", fontSize: 12 }}
                  cursor={{ stroke: "#e2e8f0" }}
                />
                <Area type="monotone" dataKey="transactions" stroke="#6366f1" strokeWidth={2}
                  fill="url(#gradTx)" name="Transactions" />
                <Area type="monotone" dataKey="flagged" stroke="#ef4444" strokeWidth={2}
                  fill="url(#gradFl)" name="Flagged" />
              </AreaChart>
            </ResponsiveContainer>
          )}
        </div>

        {/* Severity pie */}
        <div className="card p-5">
          <h2 className="font-semibold text-slate-900 text-sm mb-1">Alert Severity</h2>
          <p className="text-xs text-slate-400 mb-4">Current distribution</p>
          {alertLoading ? (
            <div className="h-48 flex items-center justify-center"><Spinner /></div>
          ) : severityData.length === 0 ? (
            <div className="h-48 flex flex-col items-center justify-center text-slate-400">
              <CheckCircle2 className="w-8 h-8 mb-2 text-emerald-300" />
              <span className="text-sm">No alerts</span>
            </div>
          ) : (
            <ResponsiveContainer width="100%" height={200}>
              <PieChart>
                <Pie data={severityData} cx="50%" cy="50%" innerRadius={50} outerRadius={75}
                  paddingAngle={3} dataKey="value">
                  {severityData.map((entry) => (
                    <Cell key={entry.name} fill={SEVERITY_COLORS[entry.name] ?? "#94a3b8"} />
                  ))}
                </Pie>
                <Legend
                  formatter={(v) => <span className="text-xs capitalize text-slate-600">{v}</span>}
                />
                <Tooltip contentStyle={{ borderRadius: 8, border: "1px solid #e2e8f0", fontSize: 12 }} />
              </PieChart>
            </ResponsiveContainer>
          )}
        </div>
      </div>

      {/* Recent alerts */}
      <div className="card p-5">
        <div className="flex items-center justify-between mb-4">
          <h2 className="font-semibold text-slate-900 text-sm">Recent Alerts</h2>
          <Link to="/alerts" className="text-xs text-brand-600 hover:underline flex items-center gap-1">
            View all <ArrowRight className="w-3 h-3" />
          </Link>
        </div>
        {!recentAlerts ? (
          <div className="flex justify-center py-8"><Spinner /></div>
        ) : recentAlerts.items.length === 0 ? (
          <div className="flex flex-col items-center py-8 text-slate-400">
            <CheckCircle2 className="w-8 h-8 mb-2 text-emerald-300" />
            <span className="text-sm">No recent alerts</span>
          </div>
        ) : (
          <div className="divide-y divide-slate-100">
            {recentAlerts.items.map((alert) => (
              <div key={alert.id} className="flex items-center gap-4 py-3">
                <div className="flex-shrink-0">
                  {alert.severity === "critical" || alert.severity === "high"
                    ? <XCircle className="w-4 h-4 text-red-500" />
                    : <Clock className="w-4 h-4 text-amber-500" />}
                </div>
                <div className="min-w-0 flex-1">
                  <p className="text-sm font-medium text-slate-800 capitalize">
                    {alert.alert_type.replace("_", " ")}
                    {alert.rule_triggered && (
                      <span className="text-slate-400 font-normal"> · {alert.rule_triggered}</span>
                    )}
                  </p>
                  <p className="text-xs text-slate-400">{formatDateTime(alert.created_at)}</p>
                </div>
                <RiskBadge level={alert.severity} size="sm" />
                <Badge variant={statusVariant(alert.status)}>{alert.status.replace("_", " ")}</Badge>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Quick actions */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
        {[
          { label: "Score a Transaction", desc: "Run fraud prediction on any transaction", to: "/prediction", icon: <ShieldAlert className="w-5 h-5 text-brand-600" /> },
          { label: "View All Transactions", desc: "Browse and filter transaction history", to: "/transactions", icon: <ArrowLeftRight className="w-5 h-5 text-brand-600" /> },
          { label: "Download Report", desc: "Export PDF or CSV report", to: "/reports", icon: <TrendingUp className="w-5 h-5 text-brand-600" /> },
        ].map((a) => (
          <Link key={a.to} to={a.to}
            className="card p-4 flex items-start gap-3 hover:border-brand-300 hover:shadow-md transition-all group">
            <div className="w-9 h-9 rounded-lg bg-brand-50 flex items-center justify-center flex-shrink-0 group-hover:bg-brand-100 transition-colors">
              {a.icon}
            </div>
            <div>
              <p className="text-sm font-semibold text-slate-800">{a.label}</p>
              <p className="text-xs text-slate-400 mt-0.5">{a.desc}</p>
            </div>
          </Link>
        ))}
      </div>
    </div>
  );
}
