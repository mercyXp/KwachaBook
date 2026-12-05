"use client";

import { Moon, Sun } from "lucide-react";
import { applyTheme, currentTheme } from "@/lib/theme";

export function ThemeToggle({ className = "", testId = "theme-toggle" }: { className?: string; testId?: string | null }) {
  return (
    <button
      type="button"
      data-testid={testId ?? undefined}
      aria-label="Toggle color theme"
      className={`inline-flex items-center gap-2 rounded-full border border-line px-3 py-2 text-sm font-semibold text-paper hover:border-accent ${className}`}
      onClick={() => applyTheme(currentTheme() === "light" ? "dark" : "light")}
    >
      <Sun size={14} className="when-light" aria-hidden="true" />
      <Moon size={14} className="when-dark" aria-hidden="true" />
      <span className="when-dark">Light mode</span>
      <span className="when-light">Dark mode</span>
    </button>
  );
}
