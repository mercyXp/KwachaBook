"use client";

import Link from "next/link";
import { useState } from "react";
import { Wallets } from "@/components/wallets";
import { Shell } from "@/components/shell";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { zmw } from "@/lib/format";

type PayResult = {
  status: string;
  simulated: boolean;
  note: string;
  provider_name: string;
  amount: string;
  payer_reference: string;
  network_label: string;
  ledger_entry: { item: string; capture_label: string; occurred_on: string; source: string } | null;
  score_before: { score: number; band: string } | null;
  score: { score: number; band: string; reasons: { text: string }[] } | null;
};

export default function PayPage() {
  const { token, user } = useAuth();
  const [amount, setAmount] = useState("180");
  const [narrative, setNarrative] = useState("tomatoes");
  const [provider, setProvider] = useState("zamtel");
  const [payer, setPayer] = useState("0971555001");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState<PayResult | null>(null);
  const stall = user?.business_name || user?.full_name || "this stall";
  const payingMwila = (user?.full_name || "").includes("Mwila");

  return (
    <Shell role="trader">
      <p className="text-xs font-semibold tracking-[0.18em] text-accent-text">SIMULATED COLLECTION</p>
      <h1 className="mt-2 text-3xl font-semibold" data-testid="pay-title">
        {payingMwila ? "Customer pays Mwila" : `Customer pays ${stall}`}
      </h1>
      <p className="mt-3 max-w-2xl text-sm leading-6 text-mist">
        A customer is paying this stall by mobile money. The trader does not type the sale. USSD, SMS, and voice stay the path for cash. This button uses the same ingestion path as a provider webhook. In the default build the rail is simulated: no wallet is debited, and the ledger line says so.
      </p>
      <form
        className="mt-6 grid max-w-3xl gap-3 sm:grid-cols-2"
        onSubmit={async (event) => {
          event.preventDefault();
          if (!token) return;
          setBusy(true);
          setError("");
          try {
            const body = await api<PayResult>(
              "/api/collections/simulate",
              {
                method: "POST",
                body: JSON.stringify({
                  amount,
                  provider,
                  payer_msisdn: payer,
                  narrative,
                }),
              },
              token,
            );
            setResult(body);
          } catch (err) {
            setError(err instanceof Error ? err.message : "Payment was not booked.");
          } finally {
            setBusy(false);
          }
        }}
      >
        <label className="text-sm text-mist" htmlFor="pay-amount">
          Amount (kwacha)
          <Input id="pay-amount" data-testid="pay-amount" className="mt-1" value={amount} onChange={(event) => setAmount(event.target.value)} inputMode="decimal" required />
        </label>
        <label className="text-sm text-mist" htmlFor="pay-item">
          What they bought
          <Input id="pay-item" className="mt-1" value={narrative} onChange={(event) => setNarrative(event.target.value)} required />
        </label>
        <label className="text-sm text-mist" htmlFor="pay-network">
          Network
          <select
            id="pay-network"
            value={provider}
            onChange={(event) => setProvider(event.target.value)}
            className="mt-1 h-11 w-full rounded-xl border border-line bg-ink px-3 text-sm text-paper"
          >
            <option value="zamtel">Zamtel Money</option>
            <option value="mtn">MTN MoMo</option>
            <option value="airtel">Airtel Money</option>
          </select>
        </label>
        <label className="text-sm text-mist" htmlFor="pay-payer">
          Customer number
          <Input id="pay-payer" className="mt-1" value={payer} onChange={(event) => setPayer(event.target.value)} inputMode="tel" required />
        </label>
        <div className="sm:col-span-2">
          <Button type="submit" data-testid="pay-submit" disabled={busy}>
            {busy ? "Posting the receipt…" : payingMwila ? "Customer pays Mwila" : "Customer pays this stall"}
          </Button>
        </div>
      </form>
      {error && <p className="mt-4 text-sm text-status-danger">{error}</p>}
      {result && (
        <Card className="mt-6 max-w-3xl" data-testid="pay-result">
          <CardHeader>
            <CardTitle>{result.ledger_entry?.capture_label || "Collection"}</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            <div className="flex flex-wrap gap-2">
              <Badge>{result.network_label}</Badge>
              {result.simulated && <Badge tone="warning">Simulated</Badge>}
              <Badge tone="neutral">{result.status}</Badge>
            </div>
            <p className="text-sm">
              Sale {result.ledger_entry?.item} {zmw(result.amount)} on {result.ledger_entry?.occurred_on}. Payer {result.payer_reference}.
            </p>
            <p className="text-sm leading-6 text-mist">{result.note}</p>
            {result.score && (
              <p className="text-sm" data-testid="pay-score">
                Score {result.score_before ? `${result.score_before.score} ${result.score_before.band} → ` : ""}
                {result.score.score} {result.score.band}
              </p>
            )}
            <ul className="space-y-1 text-sm">
              {result.score?.reasons.map((reason) => (
                <li key={reason.text}>{reason.text}</li>
              ))}
            </ul>
            <Link href="/dashboard" className="inline-block text-sm text-accent-text">
              Open the trader dashboard
            </Link>
          </CardContent>
        </Card>
      )}
      {token && (
        <div className="mt-6 max-w-3xl">
          <Wallets token={token} />
        </div>
      )}
    </Shell>
  );
}
