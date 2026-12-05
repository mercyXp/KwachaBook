"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Logo, PrototypeNote } from "@/components/brand";
import { ThemeToggle } from "@/components/theme-toggle";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { zmw } from "@/lib/format";
import { useOffline } from "@/lib/offline/context";

type Run = {
  persona: string;
  market: string;
  steps: Record<string, unknown>[];
  zra: { compliant_traders: { name: string; area: string | null; estimated_tax: string }[]; areas: { area: string; turnover: string; traders: number }[] };
};

export default function DemoPage() {
  const { token, demo, user } = useAuth();
  const offline = useOffline();
  const [run, setRun] = useState<Run | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!offline.ready) return;
    if (new URLSearchParams(window.location.search).get("offline") === "1") {
      offline.setEnabled(true);
    }
  }, [offline.ready]);

  async function runAll() {
    setBusy(true);
    setError("");
    if (offline.enabled) {
      offline.run();
      setBusy(false);
      return;
    }
    try {
      const account = user?.role === "trader" || user?.role === "admin" ? user : await demo("trader");
      const authToken = account && user?.role !== "lender" && token && (user?.role === "trader" || user?.role === "admin") ? token : window.localStorage.getItem("kwachabook.token");
      if (!authToken) throw new Error("Demo sign-in did not return a token.");
      if (user?.role === "lender") {
        await demo("trader");
      }
      const fresh = window.localStorage.getItem("kwachabook.token");
      setRun(await api<Run>("/api/demo/run", { method: "POST" }, fresh));
    } catch (err) {
      setError(
        err instanceof Error
          ? `${err.message} If the network or the server is down, turn on offline backup and run the demo again.`
          : "Demo failed",
      );
    } finally {
      setBusy(false);
    }
  }

  const steps = Object.fromEntries((run?.steps || []).map((step) => [String(step.step), step]));
  const payment = steps.customer_payment as {
    amount?: string;
    payer_reference?: string;
    note?: string;
    simulated?: boolean;
    provider?: string;
    entry?: { item: string; amount: string; capture_label?: string };
  } | undefined;
  const voice = steps.voice as { transcript?: string; entries?: { entry_type: string; item: string; amount: string }[]; speech_provider?: string; parser?: string } | undefined;
  const daily = steps.daily_sms as { sms?: string } | undefined;
  const tax = steps.fast_forward as { period?: { estimated_tax: string; turnover: string; rate_percent: string; year: number; month: number; rate_label: string } } | undefined;
  const pay = steps.pay as { reference?: string; amount?: string; simulated?: boolean } | undefined;
  const score = steps.score as { before?: { score: number; band: string }; after?: { score: number; band: string; reasons: { text: string }[] } } | undefined;
  const offer = steps.offer as { created?: boolean; offer?: { amount: string; term_days: number; message: string } } | undefined;

  return (
    <div className="min-h-screen bg-ink">
      <header className="mx-auto flex max-w-5xl items-center justify-between px-4 py-5">
        <Link href="/">
          <Logo className="h-12" />
        </Link>
        <div className="flex items-center gap-3">
          <ThemeToggle />
          <Link href={user ? "/dashboard" : "/login"} className="text-sm text-mist">
            {user ? "Dashboard" : "Sign in"}
          </Link>
        </div>
      </header>
      <main className="mx-auto max-w-5xl px-4 pb-16">
        <p className="text-xs font-semibold tracking-[0.18em] text-accent-text">GUIDED DEMO</p>
        <h1 className="mt-2 text-4xl font-semibold">Mwila sells vegetables at Soweto Market</h1>
        <p className="mt-4 max-w-3xl text-sm leading-7 text-mist">
          One button replays the whole loop from the database, not from a slide. A customer pays Mwila’s Zamtel Money till and the sale lands on its own. A voice note then records the cash sales. A daily SMS sums both. The previous month is closed, simulated Zamtel mobile money pays the sample tax, the score is recomputed, a simulated lender offer is created, and the ZRA desk can see a newly compliant trader. Run it again any time. It resets Mwila’s books first. Mobile-money receipts in this prototype are simulated.
        </p>
        <div className="mt-6 flex flex-wrap items-center gap-3">
          <button
            type="button"
            data-testid="offline-switch"
            className={offline.enabled ? "rounded-full bg-accent px-4 py-2 text-sm font-semibold text-white" : "rounded-full border border-line px-4 py-2 text-sm text-paper"}
            onClick={() => offline.setEnabled(!offline.enabled)}
          >
            {offline.enabled ? "Offline backup is on" : "Use offline backup"}
          </button>
          <Button data-testid="demo-run" disabled={busy} onClick={() => void runAll()}>
            {busy ? "Running the books…" : "Run Mwila’s day"}
          </Button>
          {offline.enabled && (
            <Button
              variant="outline"
              data-testid="offline-reset"
              onClick={() => {
                offline.reset();
                setRun(null);
              }}
            >
              Reset demo
            </Button>
          )}
        </div>
        {offline.enabled && (
          <p className="mt-3 text-sm text-status-warning">
            Offline backup. The stage clock is 5 Dec 2026 and the numbers come from a fixed seed in this browser. No server is called.
          </p>
        )}
        {error && <p className="mt-4 text-sm text-status-danger">{error}</p>}
        {offline.enabled && offline.snapshot.phase === "done" && (
          <div className="mt-8 space-y-4" data-testid="demo-result">
            <Card>
              <CardHeader>
                <CardTitle>Offline customer payment</CardTitle>
              </CardHeader>
              <CardContent>
                <p className="text-sm">Auto-captured · Zamtel Money · simulated · tomatoes {zmw("180.00")} from 0971555001.</p>
                <p className="mt-2 text-xs text-mist">Simulated Zamtel Money collection. No wallet was debited. This is not a live Zamtel Money payment.</p>
              </CardContent>
            </Card>
            <Card>
              <CardHeader>
                <CardTitle>Offline voice note</CardTitle>
              </CardHeader>
              <CardContent>
                <p className="text-sm">“nagulisha tomato 450, sold cabbage 320, bought stock 200”</p>
                <p className="mt-2 text-xs text-mist">Speech: simulated sample in the browser. Parser: rules.</p>
              </CardContent>
            </Card>
            <Card>
              <CardHeader>
                <CardTitle>Score</CardTitle>
              </CardHeader>
              <CardContent>
                <p className="tabular text-lg">71 Steady → {offline.snapshot.score} {offline.snapshot.band}</p>
                <ul className="mt-3 space-y-1 text-sm">
                  {offline.snapshot.reasons.map((reason) => (
                    <li key={reason}>{reason}</li>
                  ))}
                </ul>
              </CardContent>
            </Card>
            <Card>
              <CardHeader>
                <CardTitle>Simulated receipt</CardTitle>
              </CardHeader>
              <CardContent>
                <p className="text-sm">Paid {zmw(offline.snapshot.tax.estimated_tax)} · {offline.snapshot.tax.reference}. Simulated. Not a ZRA receipt.</p>
                <p className="mt-2 text-xs text-mist">{offline.snapshot.forecast.label}</p>
              </CardContent>
            </Card>
          </div>
        )}
        {run && voice && !offline.enabled && (
          <div className="mt-8 space-y-4" data-testid="demo-result">
            <Card>
              <CardHeader>
                <CardTitle>1 · Customer pays Mwila</CardTitle>
              </CardHeader>
              <CardContent>
                <p className="text-sm capitalize" data-testid="demo-payment">
                  {payment?.entry?.capture_label || "Auto-captured"} · {payment?.entry?.item} {zmw(payment?.amount)} from {payment?.payer_reference}
                </p>
                <p className="mt-2 text-xs text-mist">{payment?.note}</p>
                <p className="mt-2 text-xs text-mist">Provider {payment?.provider}. Mwila did not type this sale.</p>
              </CardContent>
            </Card>
            <Card>
              <CardHeader>
                <CardTitle>2 · Voice note, cash sales</CardTitle>
              </CardHeader>
              <CardContent>
                <p className="text-sm">“{voice.transcript}”</p>
                <p className="mt-2 text-xs text-mist">
                  Speech: {voice.speech_provider}. Parser: {voice.parser}.
                </p>
                <ul className="mt-3 text-sm">
                  {voice.entries?.map((entry, index) => (
                    <li key={index} className="capitalize">
                      {entry.entry_type} {entry.item} {zmw(entry.amount)}
                    </li>
                  ))}
                </ul>
              </CardContent>
            </Card>
            <Card>
              <CardHeader>
                <CardTitle>3 · Daily SMS</CardTitle>
              </CardHeader>
              <CardContent>
                <p className="text-sm leading-6">{daily?.sms}</p>
              </CardContent>
            </Card>
            <Card>
              <CardHeader>
                <CardTitle>4 · Month-end sample tax</CardTitle>
              </CardHeader>
              <CardContent>
                <p className="text-sm">
                  Turnover {zmw(tax?.period?.turnover)} · estimated tax {zmw(tax?.period?.estimated_tax)} at {tax?.period?.rate_percent}%.
                </p>
                <p className="mt-2 text-xs text-status-warning">{tax?.period?.rate_label}</p>
              </CardContent>
            </Card>
            <Card>
              <CardHeader>
                <CardTitle>5 · Simulated tax payment</CardTitle>
              </CardHeader>
              <CardContent>
                <p className="text-sm">
                  Paid {zmw(pay?.amount)} · {pay?.reference}. {pay?.simulated ? "Simulated. No wallet was debited and this is not a ZRA receipt." : ""}
                </p>
              </CardContent>
            </Card>
            <Card>
              <CardHeader>
                <CardTitle>6 · Score</CardTitle>
              </CardHeader>
              <CardContent>
                <p className="tabular text-lg" data-testid="demo-score">
                  {score?.before?.score} {score?.before?.band} → {score?.after?.score} {score?.after?.band}
                </p>
                <ul className="mt-3 space-y-1 text-sm">
                  {score?.after?.reasons.map((reason) => (
                    <li key={reason.text}>{reason.text}</li>
                  ))}
                </ul>
              </CardContent>
            </Card>
            <Card>
              <CardHeader>
                <CardTitle>7 · Lender offer</CardTitle>
              </CardHeader>
              <CardContent>
                {offer?.created && offer.offer ? (
                  <p className="text-sm">
                    Simulated offer {zmw(offer.offer.amount)} over {offer.offer.term_days} days. {offer.offer.message}
                  </p>
                ) : (
                  <p className="text-sm">No offer was created.</p>
                )}
              </CardContent>
            </Card>
            <Card>
              <CardHeader>
                <CardTitle>8 · ZRA view</CardTitle>
              </CardHeader>
              <CardContent>
                <p className="text-sm">Newly compliant on this prototype:</p>
                <ul className="mt-2 text-sm">
                  {run.zra.compliant_traders.slice(0, 6).map((row) => (
                    <li key={`${row.name}-${row.estimated_tax}`}>
                      {row.name} · {row.area} · {zmw(row.estimated_tax)}
                    </li>
                  ))}
                </ul>
                <p className="mt-4 text-xs text-mist">Area totals stay anonymous. Open the admin desk for flags and the sample rate.</p>
                <div className="mt-4 flex flex-wrap gap-2">
                  <Link href="/dashboard" className="rounded-full bg-accent px-4 py-2 text-sm font-semibold text-white">
                    Trader dashboard
                  </Link>
                  <Link href="/ussd" className="rounded-full border border-line px-4 py-2 text-sm">
                    USSD phone
                  </Link>
                  <Link href="/sms" className="rounded-full border border-line px-4 py-2 text-sm">
                    SMS
                  </Link>
                  <Link href="/admin" className="rounded-full border border-line px-4 py-2 text-sm">
                    ZRA desk
                  </Link>
                </div>
              </CardContent>
            </Card>
          </div>
        )}
        <div className="mt-10">
          <PrototypeNote />
        </div>
      </main>
    </div>
  );
}
