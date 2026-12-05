"use client";

import { useEffect, useState } from "react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { api } from "@/lib/api";

export type Wallet = {
  id: string;
  provider: string;
  network_label: string;
  wallet_number: string;
  label: string | null;
};

export function Wallets({ token }: { token: string }) {
  const [rows, setRows] = useState<Wallet[]>([]);
  const [provider, setProvider] = useState("zamtel");
  const [number, setNumber] = useState("");
  const [message, setMessage] = useState("");

  async function load() {
    const body = await api<{ wallets: Wallet[] }>("/api/wallets", {}, token);
    setRows(body.wallets);
  }

  useEffect(() => {
    let cancelled = false;
    api<{ wallets: Wallet[] }>("/api/wallets", {}, token)
      .then((body) => {
        if (!cancelled) setRows(body.wallets);
      })
      .catch((err: Error) => {
        if (!cancelled) setMessage(err.message);
      });
    return () => {
      cancelled = true;
    };
  }, [token]);

  return (
    <Card>
      <CardHeader>
        <CardTitle>Merchant wallets</CardTitle>
      </CardHeader>
      <CardContent>
        <p className="text-sm leading-6 text-mist">
          Link the Zamtel Money, MTN MoMo, or Airtel Money number customers pay. Incoming payments match this till, whichever phone you or the customer are holding.
        </p>
        <ul className="mt-3 space-y-2">
          {rows.map((row) => (
            <li key={row.id} className="flex items-center justify-between gap-3 text-sm">
              <span>
                <Badge>{row.network_label}</Badge> <span className="ml-2 tabular">{row.wallet_number}</span>
                {row.label ? <span className="text-mist"> · {row.label}</span> : null}
              </span>
              <button
                type="button"
                className="text-xs text-mist underline"
                onClick={async () => {
                  await api(`/api/wallets/${row.id}`, { method: "DELETE" }, token);
                  await load();
                }}
              >
                Remove
              </button>
            </li>
          ))}
          {rows.length === 0 && <li className="text-sm text-mist">No till linked yet. The payment simulator can use your registered number.</li>}
        </ul>
        <form
          className="mt-4 flex flex-col gap-2 sm:flex-row"
          onSubmit={async (event) => {
            event.preventDefault();
            setMessage("");
            try {
              await api("/api/wallets", { method: "POST", body: JSON.stringify({ provider, wallet_number: number }) }, token);
              setNumber("");
              await load();
              setMessage("Till linked. Payments to that number will post on this book.");
            } catch (err) {
              setMessage(err instanceof Error ? err.message : "Could not link that number.");
            }
          }}
        >
          <label className="sr-only" htmlFor="wallet-provider">
            Network
          </label>
          <select
            id="wallet-provider"
            value={provider}
            onChange={(event) => setProvider(event.target.value)}
            className="h-11 rounded-xl border border-line bg-ink px-3 text-sm text-paper"
          >
            <option value="zamtel">Zamtel Money</option>
            <option value="mtn">MTN MoMo</option>
            <option value="airtel">Airtel Money</option>
          </select>
          <label className="sr-only" htmlFor="wallet-number">
            Merchant number
          </label>
          <Input
            id="wallet-number"
            value={number}
            onChange={(event) => setNumber(event.target.value)}
            placeholder="0977…"
            inputMode="tel"
            required
          />
          <Button type="submit">Link till</Button>
        </form>
        {message && <p className="mt-3 text-sm text-mist">{message}</p>}
      </CardContent>
    </Card>
  );
}
