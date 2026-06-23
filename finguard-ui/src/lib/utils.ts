import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";
import { format, parseISO } from "date-fns";
import type { RiskLevel } from "@/types";

/** Merge Tailwind classes safely */
export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

/** Format ISO date string */
export function formatDate(iso: string, fmt = "MMM d, yyyy") {
  return format(parseISO(iso), fmt);
}

export function formatDateTime(iso: string) {
  return format(parseISO(iso), "MMM d, yyyy HH:mm");
}

/** Format currency */
export function formatCurrency(amount: string | number, currency = "USD") {
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency,
    minimumFractionDigits: 2,
  }).format(Number(amount));
}

/** Format a 0–1 fraud score as percentage */
export function formatScore(score: number | null): string {
  if (score === null) return "—";
  return `${(score * 100).toFixed(1)}%`;
}

/** Tailwind color classes for risk levels */
export const RISK_COLORS: Record<RiskLevel, { bg: string; text: string; border: string }> = {
  low:      { bg: "bg-emerald-50", text: "text-emerald-700", border: "border-emerald-200" },
  medium:   { bg: "bg-amber-50",   text: "text-amber-700",   border: "border-amber-200"   },
  high:     { bg: "bg-orange-50",  text: "text-orange-700",  border: "border-orange-200"  },
  critical: { bg: "bg-red-50",     text: "text-red-700",     border: "border-red-200"     },
};

export const RISK_DOT_COLORS: Record<RiskLevel, string> = {
  low:      "bg-emerald-500",
  medium:   "bg-amber-500",
  high:     "bg-orange-500",
  critical: "bg-red-500",
};

export const SEVERITY_COLORS: Record<string, string> = {
  critical: "#ef4444",
  high:     "#f97316",
  medium:   "#f59e0b",
  low:      "#10b981",
};

export const CHANNEL_LABELS: Record<string, string> = {
  online:  "Online",
  atm:     "ATM",
  pos:     "Point of Sale",
  wire:    "Wire",
  ach:     "ACH",
  p2p:     "P2P",
  unknown: "Unknown",
};

/** Truncate long strings */
export function truncate(str: string, max = 30): string {
  return str.length > max ? str.slice(0, max) + "…" : str;
}
