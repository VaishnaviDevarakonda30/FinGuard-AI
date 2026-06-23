import { cn } from "@/lib/utils";

interface Props { size?: "sm" | "md" | "lg"; className?: string; }

export default function Spinner({ size = "md", className }: Props) {
  const s = { sm: "w-4 h-4 border-2", md: "w-6 h-6 border-2", lg: "w-10 h-10 border-[3px]" }[size];
  return (
    <span
      role="status"
      aria-label="Loading"
      className={cn("inline-block rounded-full border-slate-200 border-t-brand-600 animate-spin", s, className)}
    />
  );
}
