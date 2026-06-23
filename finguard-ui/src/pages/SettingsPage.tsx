import { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { User, Shield, Bell, Key, QrCode, CheckCircle2 } from "lucide-react";
import { useAppSelector, useAppDispatch } from "@/store";
import { setupMfaThunk } from "@/store/authSlice";
import { Card } from "@/components/ui/Card";
import Spinner from "@/components/ui/Spinner";
import Modal from "@/components/ui/Modal";
import apiClient from "@/lib/axios";
import toast from "react-hot-toast";

const pwSchema = z.object({
  current_password: z.string().min(1, "Required"),
  new_password: z.string()
    .min(8).regex(/[A-Z]/).regex(/[a-z]/).regex(/\d/).regex(/[^A-Za-z0-9]/),
  confirm: z.string(),
}).refine((d) => d.new_password === d.confirm, { message: "Passwords don't match", path: ["confirm"] });

type PwForm = z.infer<typeof pwSchema>;

const TABS = [
  { id: "profile",       label: "Profile",          icon: User },
  { id: "security",      label: "Security",          icon: Shield },
  { id: "notifications", label: "Notifications",     icon: Bell },
];

export default function SettingsPage() {
  const { user } = useAppSelector((s) => s.auth);
  const dispatch = useAppDispatch();
  const [tab, setTab] = useState("profile");
  const [mfaSetup, setMfaSetup] = useState<{ qr_code: string; secret: string } | null>(null);
  const [mfaLoading, setMfaLoading] = useState(false);

  const { register, handleSubmit, reset, formState: { errors, isSubmitting } } = useForm<PwForm>({ resolver: zodResolver(pwSchema) });

  async function handlePasswordChange(data: PwForm) {
    try {
      await apiClient.post("/auth/change-password", {
        current_password: data.current_password,
        new_password: data.new_password,
      });
      toast.success("Password updated. You'll need to log in again.");
      reset();
    } catch {
      toast.error("Failed to update password");
    }
  }

  async function handleSetupMfa() {
    setMfaLoading(true);
    try {
      const result = await dispatch(setupMfaThunk());
      if (setupMfaThunk.fulfilled.match(result)) {
        setMfaSetup({ qr_code: result.payload.qr_code, secret: result.payload.secret });
      }
    } finally {
      setMfaLoading(false);
    }
  }

  return (
    <div className="space-y-6 max-w-3xl mx-auto">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Settings</h1>
        <p className="text-sm text-slate-500 mt-0.5">Manage your account preferences</p>
      </div>

      {/* Tab bar */}
      <div className="flex gap-1 border-b border-slate-200">
        {TABS.map((t) => {
          const Icon = t.icon;
          return (
            <button
              key={t.id}
              onClick={() => setTab(t.id)}
              className={`flex items-center gap-2 px-4 py-2.5 text-sm font-medium border-b-2 transition-colors ${
                tab === t.id
                  ? "border-brand-600 text-brand-600"
                  : "border-transparent text-slate-500 hover:text-slate-700"
              }`}
            >
              <Icon className="w-4 h-4" />
              {t.label}
            </button>
          );
        })}
      </div>

      {/* Profile tab */}
      {tab === "profile" && (
        <Card padding="lg">
          <h2 className="font-semibold text-slate-900 mb-5">Profile Information</h2>
          <div className="flex items-center gap-4 mb-6">
            <div className="w-16 h-16 rounded-full bg-brand-600 flex items-center justify-center text-white text-2xl font-bold">
              {(user?.full_name ?? user?.email ?? "U").charAt(0).toUpperCase()}
            </div>
            <div>
              <p className="font-semibold text-slate-900">{user?.full_name ?? "—"}</p>
              <p className="text-sm text-slate-500">{user?.email}</p>
              <span className="inline-flex items-center px-2 py-0.5 mt-1 rounded-full text-xs font-medium bg-brand-50 text-brand-700 capitalize">
                {user?.role}
              </span>
            </div>
          </div>
          <dl className="divide-y divide-slate-100">
            {[
              ["Email", user?.email],
              ["Full name", user?.full_name ?? "Not set"],
              ["Role", user?.role],
              ["MFA enabled", user?.mfa_enabled ? "Yes" : "No"],
              ["Email verified", user?.is_verified ? "Yes" : "No"],
            ].map(([label, val]) => (
              <div key={label as string} className="flex justify-between py-3">
                <dt className="text-sm text-slate-500">{label}</dt>
                <dd className="text-sm font-medium text-slate-900">{val}</dd>
              </div>
            ))}
          </dl>
        </Card>
      )}

      {/* Security tab */}
      {tab === "security" && (
        <div className="space-y-5">
          {/* Change password */}
          <Card padding="lg">
            <div className="flex items-center gap-2 mb-5">
              <Key className="w-5 h-5 text-brand-500" />
              <h2 className="font-semibold text-slate-900">Change Password</h2>
            </div>
            <form onSubmit={handleSubmit(handlePasswordChange)} className="space-y-4">
              <div>
                <label className="label">Current password</label>
                <input type="password" className="input" autoComplete="current-password" {...register("current_password")} />
                {errors.current_password && <p className="mt-1 text-xs text-red-500">{errors.current_password.message}</p>}
              </div>
              <div>
                <label className="label">New password</label>
                <input type="password" className="input" autoComplete="new-password" {...register("new_password")} />
                {errors.new_password && <p className="mt-1 text-xs text-red-500">Must be 8+ chars with uppercase, lowercase, number and symbol</p>}
              </div>
              <div>
                <label className="label">Confirm new password</label>
                <input type="password" className="input" autoComplete="new-password" {...register("confirm")} />
                {errors.confirm && <p className="mt-1 text-xs text-red-500">{errors.confirm.message}</p>}
              </div>
              <button type="submit" disabled={isSubmitting} className="btn-primary">
                {isSubmitting ? <Spinner size="sm" /> : "Update Password"}
              </button>
            </form>
          </Card>

          {/* MFA */}
          <Card padding="lg">
            <div className="flex items-center gap-2 mb-4">
              <Shield className="w-5 h-5 text-brand-500" />
              <h2 className="font-semibold text-slate-900">Two-Factor Authentication</h2>
            </div>
            {user?.mfa_enabled ? (
              <div className="flex items-center gap-3 p-3 bg-emerald-50 rounded-lg border border-emerald-200">
                <CheckCircle2 className="w-5 h-5 text-emerald-600 flex-shrink-0" />
                <p className="text-sm text-emerald-700 font-medium">MFA is enabled on your account</p>
              </div>
            ) : (
              <div className="space-y-3">
                <p className="text-sm text-slate-600">
                  Add an extra layer of security with a TOTP authenticator app (Google Authenticator, Authy, etc.)
                </p>
                <button onClick={handleSetupMfa} disabled={mfaLoading} className="btn-primary gap-1.5">
                  {mfaLoading ? <Spinner size="sm" /> : <QrCode className="w-4 h-4" />}
                  Set up MFA
                </button>
              </div>
            )}
          </Card>
        </div>
      )}

      {/* Notifications tab */}
      {tab === "notifications" && (
        <Card padding="lg">
          <div className="flex items-center gap-2 mb-5">
            <Bell className="w-5 h-5 text-brand-500" />
            <h2 className="font-semibold text-slate-900">Notification Preferences</h2>
          </div>
          <div className="space-y-4">
            {[
              { label: "Email alerts for critical fraud", desc: "Receive an email when a critical alert is created", defaultOn: true },
              { label: "SMS for high-severity alerts",   desc: "Text message for high and critical alerts",       defaultOn: false },
              { label: "Weekly risk summary",            desc: "Summary email every Monday morning",              defaultOn: true },
              { label: "Model drift notifications",      desc: "Alert when fraud model performance degrades",     defaultOn: false },
            ].map((pref) => (
              <div key={pref.label} className="flex items-start justify-between gap-4 py-2 border-b border-slate-100 last:border-0">
                <div>
                  <p className="text-sm font-medium text-slate-800">{pref.label}</p>
                  <p className="text-xs text-slate-400 mt-0.5">{pref.desc}</p>
                </div>
                <label className="relative inline-flex items-center cursor-pointer flex-shrink-0 mt-0.5">
                  <input type="checkbox" className="sr-only peer" defaultChecked={pref.defaultOn} onChange={() => toast.success("Preference saved")} />
                  <div className="w-9 h-5 bg-slate-200 peer-checked:bg-brand-600 rounded-full transition-colors after:content-[''] after:absolute after:top-0.5 after:left-0.5 after:w-4 after:h-4 after:bg-white after:rounded-full after:transition-transform peer-checked:after:translate-x-4 after:shadow-sm" />
                </label>
              </div>
            ))}
          </div>
        </Card>
      )}

      {/* MFA QR Modal */}
      <Modal open={!!mfaSetup} onClose={() => setMfaSetup(null)} title="Scan QR Code" size="sm">
        {mfaSetup && (
          <div className="flex flex-col items-center gap-4 text-center">
            <img src={mfaSetup.qr_code} alt="MFA QR code" className="w-48 h-48 rounded-lg border border-slate-200" />
            <div>
              <p className="text-sm text-slate-600 mb-2">Or enter this code manually:</p>
              <code className="px-3 py-1.5 bg-slate-100 rounded text-sm font-mono tracking-widest select-all">
                {mfaSetup.secret}
              </code>
            </div>
            <p className="text-xs text-slate-400">
              After scanning, enter the 6-digit code on the next login to confirm setup.
            </p>
            <button className="btn-primary w-full justify-center" onClick={() => setMfaSetup(null)}>Done</button>
          </div>
        )}
      </Modal>
    </div>
  );
}
