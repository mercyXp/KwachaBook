import { cn } from "@/lib/utils";

const tones: Record<string, string> = {
  default: "bg-accent/15 text-accent-text",
  success: "bg-leaf/15 text-leaf",
  warning: "bg-amber-500/15 text-[rgb(var(--kb-warning-ink))]",
  danger: "bg-accent/15 text-accent-text",
  neutral: "bg-paper/10 text-mist",
};

export function Badge({ className, tone = "default", ...props }: React.HTMLAttributes<HTMLSpanElement> & { tone?: keyof typeof tones }) {
  return <span className={cn("inline-flex items-center rounded-full px-2.5 py-1 text-xs font-medium", tones[tone], className)} {...props} />;
}
