"use client";

import { useEffect, useState } from "react";

export type ChartTheme = {
  grid: string;
  axis: string;
  tooltipBg: string;
  tooltipBorder: string;
  tooltipText: string;
  sales: string;
  expenses: string;
};

const dark: ChartTheme = {
  grid: "#2E3630",
  axis: "#BABABA",
  tooltipBg: "#0E1410",
  tooltipBorder: "#2E3630",
  tooltipText: "#FFFFFF",
  sales: "#4ADE80",
  expenses: "#FF8C80",
};

const light: ChartTheme = {
  grid: "#D6E0D8",
  axis: "#373737",
  tooltipBg: "#FFFFFF",
  tooltipBorder: "#D6E0D8",
  tooltipText: "#000000",
  sales: "#0F6B12",
  expenses: "#C8102E",
};

function paint(style: CSSStyleDeclaration, name: string, fallback: string) {
  const raw = style.getPropertyValue(name).trim();
  if (!raw) return fallback;
  return `rgb(${raw})`;
}

function readTheme(): ChartTheme {
  if (typeof document === "undefined") return dark;
  const fallback = document.documentElement.dataset.theme === "light" ? light : dark;
  const style = getComputedStyle(document.documentElement);
  return {
    grid: paint(style, "--kb-line", fallback.grid),
    axis: paint(style, "--kb-mist", fallback.axis),
    tooltipBg: paint(style, "--kb-panel", fallback.tooltipBg),
    tooltipBorder: paint(style, "--kb-line", fallback.tooltipBorder),
    tooltipText: paint(style, "--kb-paper", fallback.tooltipText),
    sales: paint(style, "--kb-green", fallback.sales),
    expenses: paint(style, "--kb-accent-text", fallback.expenses),
  };
}

export function useChartTheme() {
  const [theme, setTheme] = useState<ChartTheme>(dark);

  useEffect(() => {
    const sync = () => setTheme(readTheme());
    sync();
    const observer = new MutationObserver(sync);
    observer.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
    return () => observer.disconnect();
  }, []);

  return theme;
}
