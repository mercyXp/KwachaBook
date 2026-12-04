import { cn } from "@/lib/utils";

const tones: Record<string, string> = {
  default: "bg-magenta/15 text-magenta",
  success: "bg-emerald-500/15 text-[rgb(var(--kb-success-ink))]",
  warning: "bg-amber-500/15 text-[rgb(var(--kb-warning-ink))]",
  danger: "bg-red-500/15 text-[rgb(var(--kb-danger-ink))]",
  neutral: "bg-paper/10 text-mist",
};

export function Badge({ className, tone = "default", ...props }: React.HTMLAttributes<HTMLSpanElement> & { tone?: keyof typeof tones }) {
  return <span className={cn("inline-flex items-center rounded-full px-2.5 py-1 text-xs font-medium", tones[tone], className)} {...props} />;
}
