import { useState } from "react";
import { Search, Filter, Download, RefreshCw, ChevronDown } from "lucide-react";
import { useListTransactionsQuery, useSubmitFeedbackMutation, useScoreTransactionMutation } from "@/store/api/transactionsApi";
import { useListAccountsQuery } from "@/store/api/accountsApi";
import type { Transaction, TransactionFilters } from "@/types";
import RiskBadge from "@/components/ui/RiskBadge";
import Badge, { statusVariant } from "@/components/ui/Badge";
import Spinner from "@/components/ui/Spinner";
import Pagination from "@/components/ui/Pagination";
import Drawer from "@/components/ui/Drawer";
import Modal from "@/components/ui/Modal";
import EmptyState from "@/components/ui/EmptyState";
import { formatCurrency, formatDateTime, formatScore, cn } from "@/lib/utils";
import apiClient from "@/lib/axios";
import toast from "react-hot-toast";

const CHANNELS = ["online", "atm", "pos", "wire", "ach", "p2p"];
const RISK_LEVELS = ["low", "medium", "high", "critical"];
const STATUSES = ["pending", "completed", "failed", "reversed"];

export default function TransactionsPage() {
  const [filters, setFilters] = useState<TransactionFilters>({ page: 1, page_size: 20, sort_by: "transaction_at", sort_order: "desc" });
  const [search, setSearch] = useState("");
  const [selected, setSelected] = useState<Transaction | null>(null);
  const [feedbackTx, setFeedbackTx] = useState<Transaction | null>(null);
  const [feedbackIsFraud, setFeedbackIsFraud] = useState(false);
  const [feedbackNotes, setFeedbackNotes] = useState("");
  const [showFilters, setShowFilters] = useState(false);

  const { data, isLoading, isFetching, refetch } = useListTransactionsQuery({
    ...filters,
    merchant_name: search || undefined,
  });
  const { data: accounts } = useListAccountsQuery();
  const [submitFeedback, { isLoading: feedbackLoading }] = useSubmitFeedbackMutation();
  const [scoreTransaction, { isLoading: scoringId }] = useScoreTransactionMutation();

  function setFilter<K extends keyof TransactionFilters>(key: K, val: TransactionFilters[K]) {
    setFilters((f) => ({ ...f, [key]: val, page: 1 }));
  }

  async function handleFeedbackSubmit() {
    if (!feedbackTx) return;
    try {
      await submitFeedback({ id: feedbackTx.id, is_fraud: feedbackIsFraud, notes: feedbackNotes }).unwrap();
      toast.success("Feedback submitted");
      setFeedbackTx(null);
      setFeedbackNotes("");
    } catch {
      toast.error("Failed to submit feedback");
    }
  }

  async function handleScore(tx: Transaction) {
    try {
      await scoreTransaction(tx.id).unwrap();
      toast.success("Transaction scored");
      refetch();
    } catch {
      toast.error("Scoring failed");
    }
  }

  async function handleExport(format: "csv" | "pdf") {
    try {
      const params = new URLSearchParams({ format, ...Object.entries(filters).reduce((a, [k, v]) => v != null ? { ...a, [k]: String(v) } : a, {}) });
      const resp = await apiClient.get(`/transactions/export?${params}`, { responseType: "blob" });
      const url = URL.createObjectURL(new Blob([resp.data]));
      const a = document.createElement("a");
      a.href = url;
      a.download = `transactions.${format}`;
      a.click();
      URL.revokeObjectURL(url);
    } catch {
      toast.error("Export failed");
    }
  }

  return (
    <div className="space-y-5 max-w-7xl mx-auto">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Transactions</h1>
          <p className="text-sm text-slate-500 mt-0.5">
            {data ? `${data.meta.total.toLocaleString()} total` : "Loading…"}
          </p>
        </div>
        <div className="flex gap-2">
          <button onClick={() => refetch()} className="btn-secondary gap-1.5">
            <RefreshCw className={cn("w-4 h-4", isFetching && "animate-spin")} />
            Refresh
          </button>
          <div className="relative group">
            <button className="btn-secondary gap-1.5">
              <Download className="w-4 h-4" /> Export <ChevronDown className="w-3 h-3" />
            </button>
            <div className="absolute right-0 top-full mt-1 w-36 bg-white rounded-lg border border-slate-200 shadow-lg z-10 hidden group-hover:block">
              <button onClick={() => handleExport("csv")} className="w-full px-4 py-2 text-sm text-left hover:bg-slate-50">Export CSV</button>
              <button onClick={() => handleExport("pdf")} className="w-full px-4 py-2 text-sm text-left hover:bg-slate-50">Export PDF</button>
            </div>
          </div>
        </div>
      </div>

      {/* Search + filter bar */}
      <div className="card p-3 flex flex-wrap gap-3 items-center">
        <div className="relative flex-1 min-w-[180px]">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-400" />
          <input
            type="search"
            placeholder="Search merchant…"
            className="input pl-9"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>
        <button onClick={() => setShowFilters((v) => !v)} className={cn("btn-secondary gap-1.5", showFilters && "border-brand-400 text-brand-600")}>
          <Filter className="w-4 h-4" /> Filters
        </button>
        {/* Quick filters */}
        <select className="input w-auto" value={filters.status ?? ""} onChange={(e) => setFilter("status", e.target.value || undefined)}>
          <option value="">All statuses</option>
          {STATUSES.map((s) => <option key={s} value={s}>{s}</option>)}
        </select>
        <select className="input w-auto" value={filters.risk_level ?? ""} onChange={(e) => setFilter("risk_level", e.target.value || undefined)}>
          <option value="">All risks</option>
          {RISK_LEVELS.map((r) => <option key={r} value={r}>{r}</option>)}
        </select>
        <select className="input w-auto" value={filters.is_flagged === undefined ? "" : String(filters.is_flagged)} onChange={(e) => setFilter("is_flagged", e.target.value === "" ? undefined : e.target.value === "true")}>
          <option value="">All</option>
          <option value="true">Flagged only</option>
          <option value="false">Not flagged</option>
        </select>
      </div>

      {/* Expanded filters */}
      {showFilters && (
        <div className="card p-4 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 animate-fade-in">
          <div>
            <label className="label">Account</label>
            <select className="input" value={filters.account_id ?? ""} onChange={(e) => setFilter("account_id", e.target.value || undefined)}>
              <option value="">All accounts</option>
              {accounts?.map((a) => <option key={a.id} value={a.id}>{a.institution} ({a.account_type})</option>)}
            </select>
          </div>
          <div>
            <label className="label">Channel</label>
            <select className="input" value={filters.channel ?? ""} onChange={(e) => setFilter("channel", e.target.value || undefined)}>
              <option value="">All channels</option>
              {CHANNELS.map((c) => <option key={c} value={c}>{c.toUpperCase()}</option>)}
            </select>
          </div>
          <div>
            <label className="label">From date</label>
            <input type="datetime-local" className="input" onChange={(e) => setFilter("date_from", e.target.value ? new Date(e.target.value).toISOString() : undefined)} />
          </div>
          <div>
            <label className="label">To date</label>
            <input type="datetime-local" className="input" onChange={(e) => setFilter("date_to", e.target.value ? new Date(e.target.value).toISOString() : undefined)} />
          </div>
          <div>
            <label className="label">Min amount</label>
            <input type="number" min={0} className="input" placeholder="0.00" onChange={(e) => setFilter("min_amount", e.target.value ? Number(e.target.value) : undefined)} />
          </div>
          <div>
            <label className="label">Max amount</label>
            <input type="number" min={0} className="input" placeholder="Any" onChange={(e) => setFilter("max_amount", e.target.value ? Number(e.target.value) : undefined)} />
          </div>
          <div>
            <label className="label">Sort by</label>
            <select className="input" value={filters.sort_by} onChange={(e) => setFilter("sort_by", e.target.value)}>
              <option value="transaction_at">Date</option>
              <option value="amount">Amount</option>
              <option value="fraud_score">Fraud score</option>
            </select>
          </div>
          <div>
            <label className="label">Order</label>
            <select className="input" value={filters.sort_order} onChange={(e) => setFilter("sort_order", e.target.value as "asc" | "desc")}>
              <option value="desc">Newest first</option>
              <option value="asc">Oldest first</option>
            </select>
          </div>
        </div>
      )}

      {/* Table */}
      <div className="card overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-slate-100 bg-slate-50">
                {["Date", "Merchant", "Amount", "Channel", "Status", "Risk", "Score", ""].map((h) => (
                  <th key={h} className="px-4 py-3 text-left text-xs font-semibold text-slate-500 uppercase tracking-wider whitespace-nowrap">{h}</th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {isLoading ? (
                <tr><td colSpan={8} className="py-16 text-center"><Spinner size="lg" /></td></tr>
              ) : !data?.items.length ? (
                <tr><td colSpan={8}><EmptyState title="No transactions found" description="Try adjusting your filters" /></td></tr>
              ) : (
                data.items.map((tx) => (
                  <tr key={tx.id} className="hover:bg-slate-50 transition-colors cursor-pointer" onClick={() => setSelected(tx)}>
                    <td className="px-4 py-3 text-slate-500 whitespace-nowrap">{formatDateTime(tx.transaction_at)}</td>
                    <td className="px-4 py-3">
                      <div className="font-medium text-slate-800">{tx.merchant_name ?? "—"}</div>
                      {tx.merchant_category && <div className="text-xs text-slate-400">{tx.merchant_category}</div>}
                    </td>
                    <td className="px-4 py-3 font-semibold text-slate-800 whitespace-nowrap">
                      {formatCurrency(tx.amount, tx.currency)}
                      {tx.is_flagged && <span className="ml-1.5 text-red-500" title="Flagged">⚑</span>}
                    </td>
                    <td className="px-4 py-3"><Badge variant="default">{tx.channel.toUpperCase()}</Badge></td>
                    <td className="px-4 py-3"><Badge variant={statusVariant(tx.status)}>{tx.status}</Badge></td>
                    <td className="px-4 py-3">{tx.risk_level ? <RiskBadge level={tx.risk_level} size="sm" /> : <span className="text-slate-400">—</span>}</td>
                    <td className="px-4 py-3 font-mono text-slate-700">{formatScore(tx.fraud_score)}</td>
                    <td className="px-4 py-3" onClick={(e) => e.stopPropagation()}>
                      <div className="flex gap-1">
                        <button
                          className="text-xs text-brand-600 hover:underline"
                          onClick={() => handleScore(tx)}
                          disabled={scoringId}
                        >Score</button>
                        <span className="text-slate-300">·</span>
                        <button className="text-xs text-slate-500 hover:underline" onClick={() => { setFeedbackTx(tx); setFeedbackIsFraud(tx.is_fraud ?? false); }}>Review</button>
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>

        {/* Pagination */}
        {data && data.meta.total_pages > 1 && (
          <div className="flex items-center justify-between px-4 py-3 border-t border-slate-100">
            <p className="text-xs text-slate-500">
              Showing {((filters.page! - 1) * filters.page_size!) + 1}–{Math.min(filters.page! * filters.page_size!, data.meta.total)} of {data.meta.total}
            </p>
            <Pagination
              page={filters.page!}
              totalPages={data.meta.total_pages}
              onPageChange={(p) => setFilters((f) => ({ ...f, page: p }))}
            />
          </div>
        )}
      </div>

      {/* Detail Drawer */}
      <Drawer open={!!selected} onClose={() => setSelected(null)} title="Transaction Detail" width="md">
        {selected && <TransactionDetail tx={selected} onFeedback={() => { setFeedbackTx(selected); setSelected(null); }} />}
      </Drawer>

      {/* Feedback Modal */}
      <Modal
        open={!!feedbackTx}
        onClose={() => setFeedbackTx(null)}
        title="Submit Fraud Review"
        footer={
          <>
            <button className="btn-secondary" onClick={() => setFeedbackTx(null)}>Cancel</button>
            <button className="btn-primary" onClick={handleFeedbackSubmit} disabled={feedbackLoading}>
              {feedbackLoading ? <Spinner size="sm" /> : "Submit"}
            </button>
          </>
        }
      >
        <div className="space-y-4">
          <p className="text-sm text-slate-600">
            Mark this transaction as fraudulent or legitimate to improve model accuracy.
          </p>
          <div className="flex gap-3">
            {[true, false].map((v) => (
              <button
                key={String(v)}
                onClick={() => setFeedbackIsFraud(v)}
                className={cn(
                  "flex-1 py-2.5 rounded-lg border text-sm font-medium transition-colors",
                  feedbackIsFraud === v
                    ? v ? "bg-red-50 border-red-400 text-red-700" : "bg-emerald-50 border-emerald-400 text-emerald-700"
                    : "border-slate-200 text-slate-600 hover:bg-slate-50"
                )}
              >
                {v ? "🚨 Fraudulent" : "✅ Legitimate"}
              </button>
            ))}
          </div>
          <div>
            <label className="label">Notes (optional)</label>
            <textarea
              className="input min-h-[80px] resize-none"
              placeholder="Add context for the model training pipeline…"
              value={feedbackNotes}
              onChange={(e) => setFeedbackNotes(e.target.value)}
            />
          </div>
        </div>
      </Modal>
    </div>
  );
}

function TransactionDetail({ tx, onFeedback }: { tx: Transaction; onFeedback: () => void }) {
  const rows: [string, React.ReactNode][] = [
    ["ID", <span className="font-mono text-xs">{tx.id}</span>],
    ["Date", formatDateTime(tx.transaction_at)],
    ["Amount", <span className="font-semibold">{formatCurrency(tx.amount, tx.currency)}</span>],
    ["Merchant", tx.merchant_name ?? "—"],
    ["Category", tx.merchant_category ?? "—"],
    ["MCC", tx.merchant_mcc ?? "—"],
    ["Channel", <Badge variant="default">{tx.channel.toUpperCase()}</Badge>],
    ["Status", <Badge variant={statusVariant(tx.status)}>{tx.status}</Badge>],
    ["Risk level", tx.risk_level ? <RiskBadge level={tx.risk_level} /> : "—"],
    ["Fraud score", <span className="font-mono font-semibold">{formatScore(tx.fraud_score)}</span>],
    ["Model version", tx.model_version ?? "—"],
    ["Flagged", tx.is_flagged ? "Yes ⚑" : "No"],
    ["Ground truth", tx.is_fraud == null ? "Not reviewed" : tx.is_fraud ? "Fraud" : "Legitimate"],
    ["Location", tx.location_city ? `${tx.location_city}, ${tx.location_country}` : "—"],
    ["External ID", tx.external_id ?? "—"],
  ];

  return (
    <div className="space-y-4">
      <dl className="divide-y divide-slate-100">
        {rows.map(([label, val]) => (
          <div key={label} className="flex justify-between items-center py-2.5 gap-4">
            <dt className="text-xs font-medium text-slate-500 flex-shrink-0">{label}</dt>
            <dd className="text-sm text-slate-800 text-right">{val}</dd>
          </div>
        ))}
      </dl>
      <button onClick={onFeedback} className="btn-secondary w-full justify-center">
        Submit Fraud Review
      </button>
    </div>
  );
}
