import { cn, RISK_COLORS, RISK_DOT_COLORS } from "@/lib/utils";
import type { RiskLevel } from "@/types";

interface Props {
  level: RiskLevel | string | null;
  showDot?: boolean;
  size?: "sm" | "md";
}

export default function RiskBadge({ level, showDot = true, size = "md" }: Props) {
  const l = (level ?? "low") as RiskLevel;
  const colors = RISK_COLORS[l] ?? RISK_COLORS.low;
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full font-medium border capitalize",
        colors.bg, colors.text, colors.border,
        size === "sm" ? "px-2 py-0.5 text-xs" : "px-2.5 py-1 text-xs"
      )}
    >
      {showDot && (
        <span className={cn("w-1.5 h-1.5 rounded-full flex-shrink-0", RISK_DOT_COLORS[l] ?? "bg-slate-400")} />
      )}
      {l}
    </span>
  );
}
