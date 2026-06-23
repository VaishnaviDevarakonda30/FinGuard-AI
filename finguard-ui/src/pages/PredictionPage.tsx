import { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { Cpu, AlertTriangle, CheckCircle2, ShieldX, Info } from "lucide-react";
import { useScoreTransactionMutation } from "@/store/api/fraudApi";
import { useGetModelInfoQuery } from "@/store/api/fraudApi";
import { useListAccountsQuery } from "@/store/api/accountsApi";
import type { PredictionResponse } from "@/types";
import RiskBadge from "@/components/ui/RiskBadge";
import Badge, { statusVariant } from "@/components/ui/Badge";
import Spinner from "@/components/ui/Spinner";
import { Card } from "@/components/ui/Card";
import { formatScore, cn, SEVERITY_COLORS } from "@/lib/utils";
import toast from "react-hot-toast";

const schema = z.object({
  account_id: z.string().min(1, "Account is required"),
  amount: z.coerce.number({ invalid_type_error: "Enter a valid amount" }).positive("Amount must be positive"),
  currency: z.string().default("USD"),
  merchant_name: z.string().optional(),
  merchant_mcc: z.string().optional(),
  channel: z.string().default("online"),
  transaction_at: z.string().min(1, "Date/time is required"),
  location_country: z.string().optional(),
});
type FormData = z.infer<typeof schema>;

const ACTION_CONFIG = {
  allow:  { icon: <CheckCircle2 className="w-6 h-6" />, bg: "bg-emerald-50", text: "text-emerald-700", border: "border-emerald-200", label: "Allow" },
  review: { icon: <AlertTriangle className="w-6 h-6" />, bg: "bg-amber-50",   text: "text-amber-700",   border: "border-amber-200",   label: "Manual Review" },
  block:  { icon: <ShieldX className="w-6 h-6" />,      bg: "bg-red-50",     text: "text-red-700",     border: "border-red-200",     label: "Block" },
};

export default function PredictionPage() {
  const { data: accounts } = useListAccountsQuery();
  const { data: modelInfo } = useGetModelInfoQuery();
  const [scoreTransaction, { isLoading }] = useScoreTransactionMutation();
  const [result, setResult] = useState<PredictionResponse | null>(null);

  const { register, handleSubmit, formState: { errors } } = useForm<FormData>({
    resolver: zodResolver(schema),
    defaultValues: {
      currency: "USD",
      channel: "online",
      transaction_at: new Date().toISOString().slice(0, 16),
    },
  });

  async function onSubmit(data: FormData) {
    try {
      const res = await scoreTransaction({
        ...data,
        transaction_at: new Date(data.transaction_at).toISOString(),
      }).unwrap();
      setResult(res);
    } catch {
      toast.error("Scoring failed — check your inputs and try again");
    }
  }

  const actionCfg = result ? ACTION_CONFIG[result.recommended_action] : null;
  const scorePercent = result ? result.fraud_score * 100 : 0;

  return (
    <div className="max-w-5xl mx-auto space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Fraud Prediction</h1>
        <p className="text-sm text-slate-500 mt-0.5">Score a transaction in real time using the ML model + rule engine</p>
      </div>

      {/* Model status */}
      {modelInfo && (
        <div className="flex items-center gap-3 px-4 py-3 rounded-lg bg-slate-50 border border-slate-200 text-sm">
          <Cpu className="w-4 h-4 text-brand-500 flex-shrink-0" />
          <span className="text-slate-600">
            Model <span className="font-mono font-semibold text-slate-800">{modelInfo.model_version}</span>
            {" · "}{modelInfo.feature_count} features
            {" · "}
            <span className={cn("font-medium", modelInfo.status === "stub" ? "text-amber-600" : "text-emerald-600")}>
              {modelInfo.status === "stub" ? "Stub (dev)" : "Production"}
            </span>
          </span>
          <div className="ml-auto flex gap-2 text-xs text-slate-500">
            {Object.entries(modelInfo.thresholds).map(([k, v]) => (
              <span key={k} className="capitalize">{k}: <span className="font-semibold">{(v * 100).toFixed(0)}%</span></span>
            ))}
          </div>
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Input form */}
        <Card padding="lg">
          <h2 className="font-semibold text-slate-900 mb-4">Transaction Details</h2>
          <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
            <div>
              <label className="label">Account *</label>
              <select className={cn("input", errors.account_id && "border-red-400")} {...register("account_id")}>
                <option value="">Select account…</option>
                {accounts?.map((a) => (
                  <option key={a.id} value={a.id}>{a.institution} — {a.account_type} ({a.currency})</option>
                ))}
              </select>
              {errors.account_id && <p className="mt-1 text-xs text-red-500">{errors.account_id.message}</p>}
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="label">Amount *</label>
                <input type="number" step="0.01" min="0.01" className={cn("input", errors.amount && "border-red-400")}
                  placeholder="0.00" {...register("amount")} />
                {errors.amount && <p className="mt-1 text-xs text-red-500">{errors.amount.message}</p>}
              </div>
              <div>
                <label className="label">Currency</label>
                <select className="input" {...register("currency")}>
                  {["USD", "EUR", "GBP", "CAD", "AUD"].map((c) => <option key={c}>{c}</option>)}
                </select>
              </div>
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="label">Channel</label>
                <select className="input" {...register("channel")}>
                  {["online", "atm", "pos", "wire", "ach", "p2p", "unknown"].map((c) => (
                    <option key={c} value={c}>{c.toUpperCase()}</option>
                  ))}
                </select>
              </div>
              <div>
                <label className="label">Country (optional)</label>
                <input className="input" placeholder="US" maxLength={2} {...register("location_country")} />
              </div>
            </div>

            <div>
              <label className="label">Merchant name</label>
              <input className="input" placeholder="e.g. Amazon" {...register("merchant_name")} />
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="label">Merchant MCC</label>
                <input className="input" placeholder="e.g. 5411" maxLength={4} {...register("merchant_mcc")} />
              </div>
              <div>
                <label className="label">Transaction date/time *</label>
                <input type="datetime-local" className={cn("input", errors.transaction_at && "border-red-400")} {...register("transaction_at")} />
                {errors.transaction_at && <p className="mt-1 text-xs text-red-500">{errors.transaction_at.message}</p>}
              </div>
            </div>

            <button type="submit" disabled={isLoading} className="btn-primary w-full justify-center py-2.5">
              {isLoading ? <><Spinner size="sm" /> Scoring…</> : <><Cpu className="w-4 h-4" /> Score Transaction</>}
            </button>
          </form>
        </Card>

        {/* Result */}
        <div className="space-y-4">
          {!result && !isLoading && (
            <Card padding="lg" className="h-full flex flex-col items-center justify-center min-h-[300px]">
              <Cpu className="w-12 h-12 text-slate-200 mb-3" />
              <p className="text-slate-400 text-sm">Fill in transaction details and click "Score Transaction"</p>
            </Card>
          )}

          {isLoading && (
            <Card padding="lg" className="h-full flex items-center justify-center min-h-[300px]">
              <div className="flex flex-col items-center gap-3">
                <Spinner size="lg" />
                <p className="text-sm text-slate-500">Running ML scoring…</p>
              </div>
            </Card>
          )}

          {result && !isLoading && (
            <>
              {/* Score card */}
              <Card padding="lg">
                <div className="flex items-start justify-between gap-3 mb-4">
                  <div>
                    <p className="text-sm text-slate-500 font-medium">Fraud Score</p>
                    <p className="text-4xl font-bold text-slate-900 mt-1">{formatScore(result.fraud_score)}</p>
                  </div>
                  <RiskBadge level={result.risk_level} />
                </div>

                {/* Score bar */}
                <div className="w-full h-3 rounded-full bg-slate-100 overflow-hidden mb-3">
                  <div
                    className="h-full rounded-full transition-all duration-700"
                    style={{
                      width: `${scorePercent}%`,
                      backgroundColor: SEVERITY_COLORS[result.risk_level] ?? "#6366f1",
                    }}
                  />
                </div>
                <div className="flex justify-between text-xs text-slate-400 mb-4">
                  <span>0%</span><span>40%</span><span>70%</span><span>90%</span><span>100%</span>
                </div>

                {/* Recommended action */}
                {actionCfg && (
                  <div className={cn("flex items-center gap-3 p-3 rounded-lg border", actionCfg.bg, actionCfg.border)}>
                    <span className={actionCfg.text}>{actionCfg.icon}</span>
                    <div>
                      <p className={cn("font-semibold text-sm", actionCfg.text)}>Recommended: {actionCfg.label}</p>
                      <p className="text-xs text-slate-500">Latency: {result.latency_ms.toFixed(1)}ms · Model: {result.model_version}</p>
                    </div>
                  </div>
                )}
              </Card>

              {/* SHAP feature contributions */}
              <Card padding="lg">
                <div className="flex items-center gap-2 mb-3">
                  <Info className="w-4 h-4 text-brand-500" />
                  <h3 className="font-semibold text-sm text-slate-800">Top Feature Contributions</h3>
                </div>
                <div className="space-y-2.5">
                  {result.top_features.slice(0, 8).map((f) => {
                    const maxContrib = Math.max(...result.top_features.map((x) => Math.abs(x.shap_contribution)));
                    const pct = maxContrib > 0 ? (Math.abs(f.shap_contribution) / maxContrib) * 100 : 0;
                    const positive = f.shap_contribution > 0;
                    return (
                      <div key={f.feature}>
                        <div className="flex items-center justify-between mb-0.5">
                          <span className="text-xs font-mono text-slate-600 truncate max-w-[60%]">{f.feature}</span>
                          <div className="flex items-center gap-2 text-xs">
                            <span className="text-slate-400">val: {f.value.toFixed(2)}</span>
                            <span className={cn("font-semibold", positive ? "text-red-600" : "text-emerald-600")}>
                              {positive ? "+" : ""}{f.shap_contribution.toFixed(4)}
                            </span>
                          </div>
                        </div>
                        <div className="w-full h-1.5 bg-slate-100 rounded-full overflow-hidden">
                          <div
                            className={cn("h-full rounded-full", positive ? "bg-red-400" : "bg-emerald-400")}
                            style={{ width: `${pct}%` }}
                          />
                        </div>
                      </div>
                    );
                  })}
                </div>
              </Card>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
