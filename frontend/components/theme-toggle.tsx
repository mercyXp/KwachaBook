"use client";

import { applyTheme, currentTheme } from "@/lib/theme";

export function ThemeToggle({ className = "" }: { className?: string }) {
  return (
    <button
      type="button"
      data-testid="theme-toggle"
      aria-label="Toggle color theme"
      className={`rounded-full border border-line px-3 py-2 text-sm font-semibold text-paper hover:border-magenta ${className}`}
      onClick={() => applyTheme(currentTheme() === "light" ? "dark" : "light")}
    >
      <span className="when-dark">Light mode</span>
      <span className="when-light">Dark mode</span>
    </button>
  );
}
