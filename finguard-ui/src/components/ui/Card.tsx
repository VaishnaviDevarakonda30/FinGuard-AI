import { cn } from "@/lib/utils";

interface CardProps {
  children: React.ReactNode;
  className?: string;
  padding?: "none" | "sm" | "md" | "lg";
}

export function Card({ children, className, padding = "md" }: CardProps) {
  const p = { none: "", sm: "p-4", md: "p-5", lg: "p-6" }[padding];
  return (
    <div className={cn("card", p, className)}>
      {children}
    </div>
  );
}

interface StatCardProps {
  label: string;
  value: string | number;
  sub?: string;
  icon?: React.ReactNode;
  trend?: { value: number; positive?: boolean };
  color?: "default" | "red" | "amber" | "green" | "blue";
  loading?: boolean;
}

const COLOR_MAP = {
  default: "bg-slate-100 text-slate-600",
  red:     "bg-red-100 text-red-600",
  amber:   "bg-amber-100 text-amber-600",
  green:   "bg-emerald-100 text-emerald-600",
  blue:    "bg-brand-100 text-brand-600",
};

export function StatCard({ label, value, sub, icon, trend, color = "default", loading }: StatCardProps) {
  return (
    <Card className="flex items-start justify-between gap-4">
      <div className="min-w-0">
        <p className="text-sm text-slate-500 font-medium">{label}</p>
        {loading ? (
          <div className="mt-1 h-7 w-24 bg-slate-100 rounded animate-pulse" />
        ) : (
          <p className="mt-1 text-2xl font-bold text-slate-900 truncate">{value}</p>
        )}
        {sub && !loading && (
          <p className="mt-0.5 text-xs text-slate-400">{sub}</p>
        )}
        {trend != null && !loading && (
          <p className={cn("mt-1 text-xs font-medium", trend.positive ? "text-emerald-600" : "text-red-500")}>
            {trend.positive ? "↑" : "↓"} {Math.abs(trend.value)}% vs last period
          </p>
        )}
      </div>
      {icon && (
        <div className={cn("w-10 h-10 rounded-xl flex items-center justify-center flex-shrink-0", COLOR_MAP[color])}>
          {icon}
        </div>
      )}
    </Card>
  );
}
