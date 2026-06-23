import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { ShieldCheck } from "lucide-react";
import toast from "react-hot-toast";

import { useAppDispatch, useAppSelector } from "@/store";
import { clearError, verifyMfaThunk } from "@/store/authSlice";
import { cn } from "@/lib/utils";

const CODE_LENGTH = 6;

export default function MfaVerifyPage() {
  const dispatch = useAppDispatch();
  const navigate = useNavigate();
  const { mfaPending, mfaToken, loading, error, isAuthenticated } = useAppSelector((s) => s.auth);

  const [digits, setDigits] = useState<string[]>(Array(CODE_LENGTH).fill(""));
  const inputRefs = useRef<Array<HTMLInputElement | null>>([]);

  useEffect(() => {
    dispatch(clearError());
    if (!mfaPending) navigate("/login", { replace: true });
  }, [mfaPending, navigate, dispatch]);

  useEffect(() => {
    if (isAuthenticated) navigate("/dashboard", { replace: true });
  }, [isAuthenticated, navigate]);

  function handleChange(index: number, value: string) {
    if (!/^\d?$/.test(value)) return;
    const next = [...digits];
    next[index] = value;
    setDigits(next);
    if (value && index < CODE_LENGTH - 1) {
      inputRefs.current[index + 1]?.focus();
    }
    // Auto-submit when all filled
    if (value && next.every(Boolean) && next.join("").length === CODE_LENGTH) {
      submit(next.join(""));
    }
  }

  function handleKeyDown(index: number, e: React.KeyboardEvent<HTMLInputElement>) {
    if (e.key === "Backspace" && !digits[index] && index > 0) {
      inputRefs.current[index - 1]?.focus();
    }
  }

  function handlePaste(e: React.ClipboardEvent) {
    const pasted = e.clipboardData.getData("text").replace(/\D/g, "").slice(0, CODE_LENGTH);
    if (pasted.length === CODE_LENGTH) {
      const next = pasted.split("");
      setDigits(next);
      inputRefs.current[CODE_LENGTH - 1]?.focus();
      submit(pasted);
    }
    e.preventDefault();
  }

  async function submit(code: string) {
    if (!mfaToken) return;
    const result = await dispatch(verifyMfaThunk({ mfaToken, code }));
    if (verifyMfaThunk.rejected.match(result)) {
      toast.error(result.payload as string);
      setDigits(Array(CODE_LENGTH).fill(""));
      inputRefs.current[0]?.focus();
    }
  }

  return (
    <>
      <div className="flex flex-col items-center mb-6">
        <div className="w-12 h-12 bg-brand-50 rounded-full flex items-center justify-center mb-3">
          <ShieldCheck className="w-6 h-6 text-brand-600" />
        </div>
        <h2 className="text-xl font-semibold text-slate-900">Two-factor authentication</h2>
        <p className="text-sm text-slate-500 mt-1 text-center">
          Enter the 6-digit code from your authenticator app
        </p>
      </div>

      <div className="flex gap-2 justify-center mb-6" onPaste={handlePaste}>
        {digits.map((d, i) => (
          <input
            key={i}
            ref={(el) => { inputRefs.current[i] = el; }}
            type="text"
            inputMode="numeric"
            maxLength={1}
            value={d}
            onChange={(e) => handleChange(i, e.target.value)}
            onKeyDown={(e) => handleKeyDown(i, e)}
            className={cn(
              "w-11 h-12 text-center text-lg font-semibold rounded-lg border",
              "focus:border-brand-500 focus:ring-2 focus:ring-brand-100 outline-none transition-colors",
              d ? "border-brand-400 bg-brand-50" : "border-slate-300 bg-white"
            )}
            aria-label={`Digit ${i + 1}`}
          />
        ))}
      </div>

      {error && (
        <div className="mb-4 rounded-lg bg-red-50 border border-red-200 px-3 py-2 text-sm text-red-600 text-center">
          {error}
        </div>
      )}

      <button
        onClick={() => submit(digits.join(""))}
        disabled={loading || digits.join("").length < CODE_LENGTH}
        className="btn-primary w-full justify-center py-2.5"
      >
        {loading ? (
          <span className="flex items-center gap-2">
            <span className="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin" />
            Verifying…
          </span>
        ) : (
          "Verify code"
        )}
      </button>

      <p className="mt-4 text-center text-xs text-slate-400">
        Lost access to your device?{" "}
        <a href="mailto:support@finguard.ai" className="text-brand-600 hover:underline">
          Contact support
        </a>
      </p>
    </>
  );
}
