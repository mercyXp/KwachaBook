"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { API_BASE, api } from "@/lib/api";

type Health = {
  status: string;
  providers: Record<string, string>;
  demo_mode: boolean;
  service_code: string;
};

type Phase = "waking" | "ready" | "down";

export function HealthStrip() {
  const [health, setHealth] = useState<Health | null>(null);
  const [phase, setPhase] = useState<Phase>("waking");

  useEffect(() => {
    let cancelled = false;

    async function ping() {
      for (let attempt = 0; attempt < 8 && !cancelled; attempt += 1) {
        try {
          const probe = await fetch(`${API_BASE}/health`, { cache: "no-store" });
          if (!probe.ok) throw new Error("not up");
          const body = await api<Health>("/api/health");
          if (!cancelled) {
            setHealth(body);
            setPhase("ready");
          }
          return;
        } catch {
          if (!cancelled) setPhase("waking");
          await new Promise((resolve) => setTimeout(resolve, 2500));
        }
      }
      if (!cancelled) setPhase("down");
    }

    ping();
    return () => {
      cancelled = true;
    };
  }, []);

  if (phase !== "ready") {
    return (
      <div className="mt-10 rounded-2xl border border-line bg-panel p-5" data-testid="server-waking">
        <div className="text-sm font-medium">
          {phase === "waking" ? "Waking up the server…" : "The server did not answer"}
        </div>
        <p className="mt-2 text-sm leading-6 text-mist">
          {phase === "waking"
            ? "A free Render instance sleeps after a few minutes without visitors. The first request usually takes under a minute. This page will keep trying."
            : "It may still be asleep, or the API address is wrong. You can run the stage demo in this browser without the server."}
        </p>
        <Link href="/demo?offline=1" className="mt-4 inline-flex rounded-full bg-magenta px-4 py-2 text-sm font-semibold text-white">
          Use offline demo
        </Link>
      </div>
    );
  }

  if (!health) return null;
  return (
    <div className="mt-10 rounded-2xl border border-line bg-panel p-5" data-testid="provider-strip">
      <div className="text-sm font-medium">What is live on this server</div>
      <p className="mt-1 text-xs text-mist">Service code {health.service_code}. Demo login {health.demo_mode ? "is on" : "is off"}.</p>
      <dl className="mt-4 grid gap-3 sm:grid-cols-3">
        {Object.entries(health.providers).map(([key, value]) => (
          <div key={key}>
            <dt className="text-xs uppercase tracking-wide text-mist">{key.replaceAll("_", " ")}</dt>
            <dd className="mt-1 text-sm text-paper">{value}</dd>
          </div>
        ))}
      </dl>
    </div>
  );
}
