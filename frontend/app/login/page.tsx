"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { Info, Lock, Mail } from "lucide-react";
import { Logo } from "@/components/brand";
import { ThemeToggle } from "@/components/theme-toggle";
import { useAuth } from "@/lib/auth";

const demos = [
  { persona: "trader" as const, label: "Mwila · trader", identifier: "mwila@kwachabook.test", password: "DemoTrader!2026", hint: "Soweto Market vegetables" },
  { persona: "lender" as const, label: "Grace · lender", identifier: "lender@kwachabook.test", password: "DemoLender!2026", hint: "Simulated micro lender" },
  { persona: "admin" as const, label: "ZRA · admin", identifier: "admin@kwachabook.test", password: "DemoAdmin!2026", hint: "Sample rate and review flags" },
];

const DISCLAIMER =
  "Independent prototype for the ZRA × Zamtel Innovation Challenge 2026. Not an official ZRA or Zamtel service. No partnership or endorsement is claimed. USSD delivery, SMS, mobile money, tax filing, and lender offers here are simulated.";

function DeskScene() {
  return (
    <svg viewBox="0 0 640 360" className="h-auto w-full max-w-lg" aria-hidden="true">
      <ellipse cx="320" cy="300" rx="240" ry="28" fill="#C8102E" opacity="0.08" />
      <rect x="70" y="168" width="280" height="168" rx="16" fill="#fff" stroke="#111" strokeWidth="3" opacity="0.55" />
      <rect x="86" y="184" width="248" height="136" rx="8" fill="#fff7f7" stroke="#C8102E" strokeWidth="2" opacity="0.7" />
      <polyline points="110,280 150,250 190,262 230,210 270,224 310,170" fill="none" stroke="#C8102E" strokeWidth="4" strokeLinejoin="round" strokeLinecap="round" opacity="0.8" />
      <rect x="148" y="336" width="120" height="10" rx="3" fill="#111" opacity="0.35" />
      <g opacity="0.7" transform="translate(390 150)">
        <rect x="18" y="70" width="16" height="90" rx="4" fill="#0F6B12" />
        <ellipse cx="26" cy="62" rx="28" ry="16" fill="#8FCB7A" />
        <ellipse cx="8" cy="78" rx="18" ry="12" fill="#0F6B12" />
        <ellipse cx="46" cy="80" rx="20" ry="13" fill="#146B12" />
        <rect x="0" y="156" width="70" height="14" rx="4" fill="#f3d2c2" />
      </g>
      <g opacity="0.65" transform="translate(250 250)">
        <rect width="92" height="70" rx="8" fill="#fff" stroke="#111" strokeWidth="2" />
        <rect x="8" y="10" width="16" height="12" rx="2" fill="#C8102E" opacity="0.7" />
        <rect x="30" y="10" width="16" height="12" rx="2" fill="#111" opacity="0.25" />
        <rect x="52" y="10" width="16" height="12" rx="2" fill="#111" opacity="0.25" />
        <rect x="74" y="10" width="10" height="12" rx="2" fill="#0F6B12" opacity="0.7" />
        <rect x="8" y="30" width="16" height="12" rx="2" fill="#111" opacity="0.2" />
        <rect x="30" y="30" width="16" height="12" rx="2" fill="#111" opacity="0.2" />
        <rect x="52" y="30" width="16" height="12" rx="2" fill="#111" opacity="0.2" />
        <rect x="8" y="48" width="76" height="12" rx="2" fill="#C8102E" opacity="0.35" />
      </g>
    </svg>
  );
}

function Disclaimer({ className = "" }: { className?: string }) {
  return (
    <p className={`flex gap-2 text-xs leading-5 text-mist ${className}`}>
      <Info size={16} className="mt-0.5 shrink-0 text-[#C8102E]" aria-hidden="true" />
      <span>{DISCLAIMER}</span>
    </p>
  );
}

export default function LoginPage() {
  const { login, demo } = useAuth();
  const router = useRouter();
  const [identifier, setIdentifier] = useState("mwila@kwachabook.test");
  const [password, setPassword] = useState("DemoTrader!2026");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const waking = /waking up|offline|did not answer/i.test(error);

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
    <div className="relative min-h-screen overflow-x-clip bg-ink text-paper">
      <div className="pointer-events-none absolute -left-24 -top-24 h-72 w-72 rounded-full bg-[#C8102E]/15 blur-3xl" />
      <svg className="pointer-events-none absolute -left-16 -top-10 h-56 w-56 text-[#C8102E]" viewBox="0 0 200 200" aria-hidden="true">
        <path d="M0 0h200C90 20 20 90 0 200Z" fill="currentColor" opacity="0.9" />
      </svg>
      <svg className="pointer-events-none absolute -bottom-8 -right-10 h-64 w-64 text-[#C8102E]" viewBox="0 0 200 200" aria-hidden="true">
        <path d="M200 200H0c110-20 180-90 200-200Z" fill="currentColor" opacity="0.9" />
      </svg>
      <div className="pointer-events-none absolute bottom-10 right-1/3 hidden h-40 w-40 rounded-full bg-[#0F6B12]/10 blur-3xl lg:block" />

      <div className="relative mx-auto grid min-h-screen max-w-6xl lg:grid-cols-2">
        <div className="flex flex-col px-5 pb-2 pt-6 sm:px-8 lg:justify-between lg:px-10 lg:py-8">
          <div className="flex items-start justify-between gap-3">
            <Logo className="h-14 sm:h-16" />
            <ThemeToggle className="kb-theme-pill shadow-sm" />
          </div>
          <div className="kb-enter mt-8 lg:mt-0">
            <h1 className="text-4xl font-extrabold tracking-tight sm:text-5xl">
              Sign <span className="text-[#C8102E]">in</span>
            </h1>
            <div className="mt-3 h-1 w-24 rounded-full bg-gradient-to-r from-[#C8102E] to-transparent" />
            <p className="mt-4 max-w-md text-sm leading-6 text-mist sm:text-base">
              Traders, lenders, and the ZRA demo desk use the same door. The books behind it are fictional.
            </p>
          </div>
          <div className="pointer-events-none mt-6 hidden opacity-80 lg:block">
            <DeskScene />
          </div>
          <Disclaimer className="mt-8 hidden lg:flex" />
        </div>

        <div className="flex items-start px-4 py-6 sm:px-8 lg:items-center lg:py-12">
          <form onSubmit={onSubmit} className="kb-enter mx-auto w-full max-w-md rounded-[28px] border border-line bg-white p-6 text-neutral-950 shadow-[0_20px_60px_rgba(0,0,0,0.08)] sm:p-8">
            <label className="block text-sm font-medium" htmlFor="login-identifier">
              Phone or email
              <span className="relative mt-2 block">
                <Mail size={16} className="pointer-events-none absolute left-4 top-1/2 -translate-y-1/2 text-neutral-400" aria-hidden="true" />
                <input
                  id="login-identifier"
                  className="h-12 w-full rounded-full border border-neutral-200 bg-white pl-11 pr-4 text-sm text-neutral-950 outline-none focus:border-[#C8102E]"
                  value={identifier}
                  onChange={(event) => setIdentifier(event.target.value)}
                  autoComplete="username"
                  data-testid="login-identifier"
                />
              </span>
            </label>
            <label className="mt-4 block text-sm font-medium" htmlFor="login-password">
              Password
              <span className="relative mt-2 block">
                <Lock size={16} className="pointer-events-none absolute left-4 top-1/2 -translate-y-1/2 text-neutral-400" aria-hidden="true" />
                <input
                  id="login-password"
                  className="h-12 w-full rounded-full border border-neutral-200 bg-white pl-11 pr-4 text-sm text-neutral-950 outline-none focus:border-[#C8102E]"
                  type="password"
                  value={password}
                  onChange={(event) => setPassword(event.target.value)}
                  autoComplete="current-password"
                  data-testid="login-password"
                />
              </span>
            </label>
            {error && (
              <p className="mt-3 text-sm font-medium text-[#9f1239]">
                {error}{" "}
                {waking && (
                  <Link href="/demo?offline=1" className="font-semibold text-[#C8102E] underline">
                    Use offline demo
                  </Link>
                )}
              </p>
            )}
            <button
              type="submit"
              className="mt-5 inline-flex h-12 w-full items-center justify-center gap-2 rounded-full bg-[#C8102E] text-sm font-semibold text-white kb-lift disabled:opacity-60"
              disabled={busy}
              data-testid="login-submit"
            >
              {busy ? "Signing in…" : "Sign in"}
              {!busy && <span aria-hidden="true">→</span>}
            </button>
            <div className="my-5 flex items-center gap-3 text-xs uppercase tracking-[0.16em] text-neutral-400">
              <span className="h-px flex-1 bg-neutral-200" />
              or
              <span className="h-px flex-1 bg-neutral-200" />
            </div>
            <div className="grid gap-2">
              {demos.map((item) => (
                <button
                  key={item.persona}
                  type="button"
                  data-testid={`demo-${item.persona}`}
                  className="rounded-2xl border border-neutral-200 px-4 py-3 text-left hover:border-[#C8102E] disabled:opacity-60"
                  disabled={busy}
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
                  <div className="text-xs text-neutral-500">{item.hint}</div>
                </button>
              ))}
            </div>
          </form>
        </div>
        <Disclaimer className="px-5 pb-8 lg:hidden" />
      </div>
    </div>
  );
}
