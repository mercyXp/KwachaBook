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
  grid: "#2A2A2E",
  axis: "#A1A1AA",
  tooltipBg: "#121214",
  tooltipBorder: "#2A2A2E",
  tooltipText: "#F4F4F5",
  sales: "#F81884",
  expenses: "#6B6B76",
};

const light: ChartTheme = {
  grid: "#E4E4E7",
  axis: "#3F3F46",
  tooltipBg: "#FFFFFF",
  tooltipBorder: "#E4E4E7",
  tooltipText: "#121214",
  sales: "#D91372",
  expenses: "#A1A1AA",
};

function readTheme(): ChartTheme {
  if (typeof document === "undefined") return dark;
  return document.documentElement.dataset.theme === "light" ? light : dark;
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
