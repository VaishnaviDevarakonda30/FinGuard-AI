import { useState } from "react";
import { CreditCard, Plus, Trash2, TrendingUp, RefreshCw } from "lucide-react";
import {
  useListAccountsQuery, useGetAccountRiskProfileQuery,
  useCreateAccountMutation, useDeleteAccountMutation,
} from "@/store/api/accountsApi";
import type { Account } from "@/types";
import RiskBadge from "@/components/ui/RiskBadge";
import Spinner from "@/components/ui/Spinner";
import Modal from "@/components/ui/Modal";
import Drawer from "@/components/ui/Drawer";
import EmptyState from "@/components/ui/EmptyState";
import { formatDate, formatScore } from "@/lib/utils";
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from "recharts";
import toast from "react-hot-toast";

export default function AccountsPage() {
  const { data: accounts, isLoading, refetch } = useListAccountsQuery();
  const [createAccount] = useCreateAccountMutation();
  const [deleteAccount] = useDeleteAccountMutation();
  const [selected, setSelected] = useState<Account | null>(null);
  const [showCreate, setShowCreate] = useState(false);
  const [form, setForm] = useState({ institution: "", account_number: "", account_type: "checking", currency: "USD" });
  const [creating, setCreating] = useState(false);
  const [deleteConfirm, setDeleteConfirm] = useState<Account | null>(null);

  async function handleCreate() {
    if (!form.institution || !form.account_number) {
      toast.error("Institution and account number are required");
      return;
    }
    setCreating(true);
    try {
      await createAccount(form).unwrap();
      toast.success("Account added");
      setShowCreate(false);
      setForm({ institution: "", account_number: "", account_type: "checking", currency: "USD" });
    } catch {
      toast.error("Failed to create account");
    } finally {
      setCreating(false);
    }
  }

  async function handleDelete() {
    if (!deleteConfirm) return;
    try {
      await deleteAccount(deleteConfirm.id).unwrap();
      toast.success("Account removed");
      setDeleteConfirm(null);
      setSelected(null);
    } catch {
      toast.error("Failed to remove account");
    }
  }

  const TYPE_COLORS: Record<string, string> = {
    checking:   "bg-blue-100 text-blue-700",
    savings:    "bg-emerald-100 text-emerald-700",
    credit:     "bg-purple-100 text-purple-700",
    investment: "bg-amber-100 text-amber-700",
  };

  return (
    <div className="space-y-6 max-w-5xl mx-auto">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Accounts</h1>
          <p className="text-sm text-slate-500 mt-0.5">{accounts?.length ?? 0} linked account{accounts?.length !== 1 ? "s" : ""}</p>
        </div>
        <div className="flex gap-2">
          <button onClick={() => refetch()} className="btn-secondary"><RefreshCw className="w-4 h-4" /></button>
          <button onClick={() => setShowCreate(true)} className="btn-primary gap-1.5">
            <Plus className="w-4 h-4" /> Add Account
          </button>
        </div>
      </div>

      {isLoading ? (
        <div className="flex justify-center py-16"><Spinner size="lg" /></div>
      ) : !accounts?.length ? (
        <div className="card">
          <EmptyState
            icon={<CreditCard className="w-10 h-10" />}
            title="No accounts linked"
            description="Add a bank account to start monitoring transactions"
            action={<button onClick={() => setShowCreate(true)} className="btn-primary">Add Account</button>}
          />
        </div>
      ) : (
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          {accounts.map((account) => (
            <button
              key={account.id}
              onClick={() => setSelected(account)}
              className="card p-5 text-left hover:border-brand-300 hover:shadow-md transition-all group"
            >
              <div className="flex items-start justify-between gap-3 mb-3">
                <div className="w-10 h-10 rounded-xl bg-slate-100 flex items-center justify-center flex-shrink-0 group-hover:bg-brand-50 transition-colors">
                  <CreditCard className="w-5 h-5 text-slate-500 group-hover:text-brand-600 transition-colors" />
                </div>
                <div className="flex gap-2 flex-wrap justify-end">
                  <span className={`px-2 py-0.5 rounded-full text-xs font-medium capitalize ${TYPE_COLORS[account.account_type] ?? "bg-slate-100 text-slate-600"}`}>
                    {account.account_type}
                  </span>
                  {account.risk_level && <RiskBadge level={account.risk_level} size="sm" />}
                </div>
              </div>
              <p className="font-semibold text-slate-900">{account.institution}</p>
              <p className="text-sm text-slate-500 mt-0.5">{account.currency} account</p>
              {account.risk_score != null && (
                <div className="mt-3">
                  <div className="flex items-center justify-between text-xs text-slate-500 mb-1">
                    <span>Risk score</span>
                    <span className="font-mono font-semibold">{formatScore(account.risk_score)}</span>
                  </div>
                  <div className="w-full h-1.5 bg-slate-100 rounded-full overflow-hidden">
                    <div
                      className="h-full rounded-full bg-brand-500"
                      style={{ width: `${account.risk_score * 100}%` }}
                    />
                  </div>
                </div>
              )}
              {account.last_synced_at && (
                <p className="text-xs text-slate-400 mt-2">Synced {formatDate(account.last_synced_at)}</p>
              )}
            </button>
          ))}
        </div>
      )}

      {/* Risk Profile Drawer */}
      <Drawer open={!!selected} onClose={() => setSelected(null)} title="Account Risk Profile" width="md">
        {selected && <AccountRiskProfile account={selected} onDelete={() => setDeleteConfirm(selected)} />}
      </Drawer>

      {/* Create Modal */}
      <Modal
        open={showCreate}
        onClose={() => setShowCreate(false)}
        title="Add Account"
        footer={
          <>
            <button className="btn-secondary" onClick={() => setShowCreate(false)}>Cancel</button>
            <button className="btn-primary" onClick={handleCreate} disabled={creating}>
              {creating ? <Spinner size="sm" /> : "Add Account"}
            </button>
          </>
        }
      >
        <div className="space-y-4">
          <div>
            <label className="label">Institution *</label>
            <input className="input" placeholder="Chase, Bank of America…" value={form.institution} onChange={(e) => setForm((f) => ({ ...f, institution: e.target.value }))} />
          </div>
          <div>
            <label className="label">Account number *</label>
            <input className="input" placeholder="Last 4 digits or full number" value={form.account_number} onChange={(e) => setForm((f) => ({ ...f, account_number: e.target.value }))} />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="label">Type</label>
              <select className="input" value={form.account_type} onChange={(e) => setForm((f) => ({ ...f, account_type: e.target.value }))}>
                {["checking", "savings", "credit", "investment"].map((t) => <option key={t} value={t}>{t}</option>)}
              </select>
            </div>
            <div>
              <label className="label">Currency</label>
              <select className="input" value={form.currency} onChange={(e) => setForm((f) => ({ ...f, currency: e.target.value }))}>
                {["USD", "EUR", "GBP", "CAD", "AUD"].map((c) => <option key={c}>{c}</option>)}
              </select>
            </div>
          </div>
        </div>
      </Modal>

      {/* Delete confirm */}
      <Modal
        open={!!deleteConfirm}
        onClose={() => setDeleteConfirm(null)}
        title="Remove Account"
        footer={
          <>
            <button className="btn-secondary" onClick={() => setDeleteConfirm(null)}>Cancel</button>
            <button className="bg-red-600 hover:bg-red-700 text-white btn-primary" onClick={handleDelete}>Remove</button>
          </>
        }
      >
        <p className="text-sm text-slate-600">
          Are you sure you want to remove <strong>{deleteConfirm?.institution}</strong>?
          All linked transactions will also be deleted.
        </p>
      </Modal>
    </div>
  );
}

function AccountRiskProfile({ account, onDelete }: { account: Account; onDelete: () => void }) {
  const { data: profile, isLoading } = useGetAccountRiskProfileQuery(account.id);

  if (isLoading) return <div className="flex justify-center py-16"><Spinner size="lg" /></div>;

  const historyData = profile?.score_history.map((h) => ({
    date: formatDate(h.scored_at, "MMM d"),
    score: parseFloat((h.score * 100).toFixed(1)),
  })) ?? [];

  return (
    <div className="space-y-5">
      <div className="flex items-center gap-3">
        <div className="w-12 h-12 rounded-xl bg-brand-50 flex items-center justify-center">
          <CreditCard className="w-6 h-6 text-brand-600" />
        </div>
        <div>
          <p className="font-semibold text-slate-900">{account.institution}</p>
          <p className="text-sm text-slate-500 capitalize">{account.account_type} · {account.currency}</p>
        </div>
      </div>

      {/* Stats */}
      {profile && (
        <div className="grid grid-cols-3 gap-3">
          {[
            { label: "Transactions", value: profile.transaction_count },
            { label: "Flagged", value: profile.flagged_transaction_count },
            { label: "Open Alerts", value: profile.open_alert_count },
          ].map((s) => (
            <div key={s.label} className="bg-slate-50 rounded-lg p-3 text-center">
              <p className="text-xl font-bold text-slate-900">{s.value}</p>
              <p className="text-xs text-slate-500 mt-0.5">{s.label}</p>
            </div>
          ))}
        </div>
      )}

      {/* Risk score */}
      {account.risk_score != null && (
        <div className="bg-slate-50 rounded-lg p-4">
          <div className="flex items-center justify-between mb-2">
            <span className="text-sm font-medium text-slate-600 flex items-center gap-1.5">
              <TrendingUp className="w-4 h-4" /> Current Risk Score
            </span>
            {account.risk_level && <RiskBadge level={account.risk_level} />}
          </div>
          <p className="text-3xl font-bold text-slate-900">{formatScore(account.risk_score)}</p>
        </div>
      )}

      {/* Score history chart */}
      {historyData.length > 1 && (
        <div>
          <p className="text-xs font-medium text-slate-500 mb-2">Score History</p>
          <ResponsiveContainer width="100%" height={120}>
            <LineChart data={historyData} margin={{ top: 4, right: 4, bottom: 0, left: -25 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" />
              <XAxis dataKey="date" tick={{ fontSize: 10, fill: "#94a3b8" }} tickLine={false} axisLine={false} />
              <YAxis tick={{ fontSize: 10, fill: "#94a3b8" }} tickFormatter={(v) => `${v}%`} tickLine={false} axisLine={false} />
              <Tooltip formatter={(v: number) => `${v}%`} contentStyle={{ borderRadius: 8, fontSize: 11 }} />
              <Line type="monotone" dataKey="score" stroke="#6366f1" strokeWidth={2} dot={false} />
            </LineChart>
          </ResponsiveContainer>
        </div>
      )}

      <button
        onClick={onDelete}
        className="w-full flex items-center justify-center gap-2 py-2.5 rounded-lg border border-red-200 text-red-600 text-sm font-medium hover:bg-red-50 transition-colors"
      >
        <Trash2 className="w-4 h-4" /> Remove Account
      </button>
    </div>
  );
}
