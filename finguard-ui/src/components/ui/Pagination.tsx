import { ChevronLeft, ChevronRight } from "lucide-react";
import { cn } from "@/lib/utils";

interface Props {
  page: number;
  totalPages: number;
  onPageChange: (p: number) => void;
  className?: string;
}

export default function Pagination({ page, totalPages, onPageChange, className }: Props) {
  if (totalPages <= 1) return null;

  const pages: (number | "…")[] = [];
  if (totalPages <= 7) {
    for (let i = 1; i <= totalPages; i++) pages.push(i);
  } else {
    pages.push(1);
    if (page > 3) pages.push("…");
    for (let i = Math.max(2, page - 1); i <= Math.min(totalPages - 1, page + 1); i++) pages.push(i);
    if (page < totalPages - 2) pages.push("…");
    pages.push(totalPages);
  }

  const btn = (content: React.ReactNode, target: number, disabled: boolean, active = false) => (
    <button
      key={String(target) + String(active)}
      disabled={disabled}
      onClick={() => !disabled && onPageChange(target)}
      className={cn(
        "w-8 h-8 flex items-center justify-center rounded-lg text-sm font-medium transition-colors",
        active
          ? "bg-brand-600 text-white"
          : "text-slate-600 hover:bg-slate-100 disabled:opacity-40 disabled:cursor-not-allowed"
      )}
    >
      {content}
    </button>
  );

  return (
    <div className={cn("flex items-center gap-1", className)}>
      {btn(<ChevronLeft className="w-4 h-4" />, page - 1, page === 1)}
      {pages.map((p, i) =>
        p === "…"
          ? <span key={`ellipsis-${i}`} className="w-8 text-center text-slate-400 text-sm">…</span>
          : btn(p, p, false, p === page)
      )}
      {btn(<ChevronRight className="w-4 h-4" />, page + 1, page === totalPages)}
    </div>
  );
}
