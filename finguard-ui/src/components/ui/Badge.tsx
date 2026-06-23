import { cn } from "@/lib/utils";

type Variant = "default" | "success" | "warning" | "danger" | "info" | "purple";

const VARIANTS: Record<Variant, string> = {
  default: "bg-slate-100 text-slate-600 border-slate-200",
  success: "bg-emerald-50 text-emerald-700 border-emerald-200",
  warning: "bg-amber-50 text-amber-700 border-amber-200",
  danger:  "bg-red-50 text-red-700 border-red-200",
  info:    "bg-brand-50 text-brand-700 border-brand-200",
  purple:  "bg-purple-50 text-purple-700 border-purple-200",
};

interface BadgeProps {
  children: React.ReactNode;
  variant?: Variant;
  className?: string;
}

export default function Badge({ children, variant = "default", className }: BadgeProps) {
  return (
    <span className={cn(
      "inline-flex items-center px-2 py-0.5 rounded-full text-xs font-medium border",
      VARIANTS[variant], className
    )}>
      {children}
    </span>
  );
}

export function statusVariant(status: string): Variant {
  const map: Record<string, Variant> = {
    open:          "danger",
    investigating: "warning",
    resolved:      "success",
    false_positive:"default",
    completed:     "success",
    pending:       "warning",
    failed:        "danger",
    reversed:      "purple",
    allow:         "success",
    review:        "warning",
    block:         "danger",
  };
  return map[status] ?? "default";
}
