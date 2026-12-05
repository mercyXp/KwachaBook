import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}", "./lib/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: "rgb(var(--kb-ink) / <alpha-value>)",
        panel: "rgb(var(--kb-panel) / <alpha-value>)",
        line: "rgb(var(--kb-line) / <alpha-value>)",
        mist: "rgb(var(--kb-mist) / <alpha-value>)",
        paper: "rgb(var(--kb-paper) / <alpha-value>)",
        magenta: "rgb(var(--kb-magenta) / <alpha-value>)",
        success: "#16A34A",
        warning: "#D97706",
        danger: "#DC2626",
      },
      fontFamily: {
        sans: [
          "ui-sans-serif",
          "system-ui",
          "-apple-system",
          "Segoe UI",
          "Roboto",
          "Helvetica Neue",
          "Arial",
          "Noto Sans",
          "sans-serif",
        ],
        mono: [
          "ui-monospace",
          "SFMono-Regular",
          "Cascadia Mono",
          "Segoe UI Mono",
          "Menlo",
          "Consolas",
          "monospace",
        ],
      },
      boxShadow: {
        glow: "0 0 0 1px rgba(248,24,132,0.35)",
      },
    },
  },
  plugins: [],
};

export default config;
