"use client";

import { useEffect, useState } from "react";
import { Shell } from "@/components/shell";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { zmw } from "@/lib/format";

type Portfolio = {
  lender: string | null;
  disclaimer: string;
  traders: { trader: { id: string; full_name: string; business_name: string | null; business_type: string | null; area: string | null }; score: { score: number; band: string; reasons: { text: string }[] } | null }[];
  offers: { id: string; trader_id: string; amount: string; status: string; term_days: number; simulated: boolean }[];
};

export default function LenderPage() {
  const { token } = useAuth();
  const [data, setData] = useState<Portfolio | null>(null);
  const [message, setMessage] = useState("");

  async function load() {
    if (!token) return;
    setData(await api<Portfolio>("/api/lender/portfolio", {}, token));
  }

  useEffect(() => {
    load().catch((err: Error) => setMessage(err.message));
  }, [token]);

  return (
    <Shell role="lender">
      <h1 className="text-3xl font-semibold">{data?.lender || "Lender desk"}</h1>
      <p className="mt-2 max-w-2xl text-sm leading-6 text-mist">{data?.disclaimer}</p>
      {message && <p className="mt-3 text-sm text-status-danger">{message}</p>}
      <div className="mt-6 grid gap-4">
        {data?.traders.map((row) => (
          <Card key={row.trader.id}>
            <CardHeader className="flex flex-row items-center justify-between">
              <CardTitle>
                {row.trader.full_name}
                <span className="mt-1 block text-xs font-normal text-mist">
                  {row.trader.business_name} · {row.trader.area}
                </span>
              </CardTitle>
              <div className="text-right">
                <div className="tabular text-2xl text-accent-text">{row.score?.score ?? "—"}</div>
                <div className="text-xs text-mist">{row.score?.band}</div>
              </div>
            </CardHeader>
            <CardContent>
              <ul className="space-y-1 text-sm">
                {row.score?.reasons.slice(0, 3).map((reason) => (
                  <li key={reason.text}>{reason.text}</li>
                ))}
              </ul>
              <Button
                className="mt-4"
                variant="outline"
                onClick={async () => {
                  if (!token || !row.score || row.score.score < 60) {
                    setMessage("This simulated desk offers from a score of 60.");
                    return;
                  }
                  await api("/api/lender/offers", { method: "POST", body: JSON.stringify({ trader_id: row.trader.id }) }, token);
                  setMessage(`Offer sent to ${row.trader.full_name}. It is simulated.`);
                  await load();
                }}
              >
                Send simulated offer
              </Button>
            </CardContent>
          </Card>
        ))}
        {data && data.traders.length === 0 && <p className="text-sm text-mist">No trader has consented yet. Run Mwila’s demo, then come back.</p>}
      </div>
      {data && data.offers.length > 0 && (
        <div className="mt-8">
          <h2 className="text-lg font-semibold">Offers</h2>
          <ul className="mt-3 space-y-2 text-sm">
            {data.offers.map((offer) => (
              <li key={offer.id} className="flex items-center justify-between rounded-xl border border-line px-4 py-3">
                <span>
                  {zmw(offer.amount)} · {offer.term_days} days
                </span>
                <Badge tone={offer.simulated ? "warning" : "success"}>{offer.status}</Badge>
              </li>
            ))}
          </ul>
        </div>
      )}
    </Shell>
  );
}
