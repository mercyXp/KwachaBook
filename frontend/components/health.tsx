"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/api";

type Health = {
  status: string;
  providers: Record<string, string>;
  demo_mode: boolean;
  service_code: string;
};

export function HealthStrip() {
  const [health, setHealth] = useState<Health | null>(null);
  useEffect(() => {
    api<Health>("/api/health")
      .then(setHealth)
      .catch(() => setHealth(null));
  }, []);
  if (!health) return null;
  return (
    <div className="mt-10 rounded-2xl border border-line bg-panel p-5" data-testid="provider-strip">
      <div className="text-sm font-medium">What is live on this server</div>
      <p className="mt-1 text-xs text-mist">Service code {health.service_code}. Demo login {health.demo_mode ? "is on" : "is off"}.</p>
      <dl className="mt-4 grid gap-3 sm:grid-cols-3">
        {Object.entries(health.providers).map(([key, value]) => (
          <div key={key}>
            <dt className="text-xs uppercase tracking-wide text-mist">{key.replaceAll("_", " ")}</dt>
            <dd className="mt-1 text-sm text-white">{value}</dd>
          </div>
        ))}
      </dl>
    </div>
  );
}
