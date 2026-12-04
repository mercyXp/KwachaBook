"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { Logo, PrototypeNote } from "@/components/brand";
import { ThemeToggle } from "@/components/theme-toggle";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { useAuth } from "@/lib/auth";

const demos = [
  { persona: "trader" as const, label: "Mwila · trader", identifier: "mwila@kwachabook.test", password: "DemoTrader!2026", hint: "Soweto Market vegetables" },
  { persona: "lender" as const, label: "Grace · lender", identifier: "lender@kwachabook.test", password: "DemoLender!2026", hint: "Simulated micro lender" },
  { persona: "admin" as const, label: "ZRA · admin", identifier: "admin@kwachabook.test", password: "DemoAdmin!2026", hint: "Sample rate and review flags" },
];

export default function LoginPage() {
  const { login, demo } = useAuth();
  const router = useRouter();
  const [identifier, setIdentifier] = useState("mwila@kwachabook.test");
  const [password, setPassword] = useState("DemoTrader!2026");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  function go(role: string) {
    router.push(role === "lender" ? "/lender" : role === "admin" ? "/admin" : "/dashboard");
  }

  async function onSubmit(event: React.FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      const user = await login(identifier, password);
      go(user.role);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not sign in");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="grid min-h-screen lg:grid-cols-2">
      <div className="flex flex-col justify-between bg-ink p-8">
        <div className="flex items-start justify-between gap-4">
          <Logo className="h-16" />
          <ThemeToggle />
        </div>
        <div>
          <h1 className="text-4xl font-semibold">Sign in</h1>
          <p className="mt-3 max-w-md text-sm leading-6 text-mist">
            Traders, lenders, and the ZRA demo desk use the same door. The books behind it are fictional.
          </p>
        </div>
        <PrototypeNote compact />
      </div>
      <div className="flex items-center bg-panel px-6 py-12">
        <form onSubmit={onSubmit} className="mx-auto w-full max-w-md space-y-4">
          <label className="block text-sm">
            Phone or email
            <Input className="mt-1" value={identifier} onChange={(event) => setIdentifier(event.target.value)} autoComplete="username" data-testid="login-identifier" />
          </label>
          <label className="block text-sm">
            Password
            <Input className="mt-1" type="password" value={password} onChange={(event) => setPassword(event.target.value)} autoComplete="current-password" data-testid="login-password" />
          </label>
          {error && <p className="text-sm text-status-danger">{error}</p>}
          <Button type="submit" className="w-full" disabled={busy} data-testid="login-submit">
            {busy ? "Signing in…" : "Sign in"}
          </Button>
          <div className="grid gap-2 pt-2">
            {demos.map((item) => (
              <button
                key={item.persona}
                type="button"
                data-testid={`demo-${item.persona}`}
                className="rounded-2xl border border-line px-4 py-3 text-left hover:border-magenta"
                onClick={async () => {
                  setIdentifier(item.identifier);
                  setPassword(item.password);
                  setBusy(true);
                  setError("");
                  try {
                    const user = await demo(item.persona);
                    go(user.role);
                  } catch (err) {
                    setError(err instanceof Error ? err.message : "Demo sign-in failed. Has the database been seeded?");
                  } finally {
                    setBusy(false);
                  }
                }}
              >
                <div className="text-sm font-semibold">{item.label}</div>
                <div className="text-xs text-mist">{item.hint}</div>
              </button>
            ))}
          </div>
        </form>
      </div>
    </div>
  );
}
