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
        accent: "rgb(var(--kb-accent) / <alpha-value>)",
        "accent-text": "rgb(var(--kb-accent-text) / <alpha-value>)",
        leaf: "rgb(var(--kb-green) / <alpha-value>)",
        success: "rgb(var(--kb-green) / <alpha-value>)",
        warning: "#D97706",
        danger: "rgb(var(--kb-accent) / <alpha-value>)",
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
        glow: "0 0 0 1px rgba(200,16,46,0.45)",
      },
    },
  },
  plugins: [],
};

export default config;
