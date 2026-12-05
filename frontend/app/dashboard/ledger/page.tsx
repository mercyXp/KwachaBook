"use client";

import { useEffect, useState } from "react";
import { Shell } from "@/components/shell";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Textarea } from "@/components/ui/input";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { zmw } from "@/lib/format";

type Entry = {
  id: string;
  entry_type: string;
  item: string;
  amount: string;
  occurred_on: string;
  source: string;
  capture_label?: string;
  payer_ref?: string | null;
  parser: string | null;
  confidence: string | null;
};

export default function LedgerPage() {
  const { token } = useAuth();
  const [entries, setEntries] = useState<Entry[]>([]);
  const [text, setText] = useState("sold tomatoes 150");
  const [message, setMessage] = useState("");

  async function load() {
    if (!token) return;
    const body = await api<{ entries: Entry[] }>("/api/ledger", {}, token);
    setEntries(body.entries);
  }

  useEffect(() => {
    load().catch((err: Error) => setMessage(err.message));
  }, [token]);

  return (
    <Shell role="trader">
      <h1 className="text-3xl font-semibold">Ledger</h1>
      <p className="mt-2 max-w-2xl text-sm text-mist">
        Every line is stored as kwacha and ngwee, not a floating-point guess. Auto-captured mobile money posts on its own. Typed lines here, and USSD, SMS, and voice, are cash. Add a cash line in plain text if you are not on USSD.
      </p>
      <form
        className="mt-6 flex flex-col gap-3 sm:flex-row"
        onSubmit={async (event) => {
          event.preventDefault();
          if (!token) return;
          const result = await api<{ entries: Entry[]; note: string }>("/api/ledger/text", { method: "POST", body: JSON.stringify({ text, channel: "manual" }) }, token);
          setMessage(result.note);
          setText("");
          await load();
        }}
      >
        <Textarea value={text} onChange={(event) => setText(event.target.value)} className="min-h-11 sm:min-h-11" />
        <Button type="submit">Add</Button>
      </form>
      {message && <p className="mt-3 text-sm text-mist">{message}</p>}
      <Card className="mt-6">
        <CardContent className="overflow-x-auto pt-5">
          <table className="w-full text-left text-sm">
            <thead className="text-xs uppercase tracking-wide text-mist">
              <tr>
                <th className="py-2">Date</th>
                <th>Type</th>
                <th>Item</th>
                <th>Source</th>
                <th className="text-right">Amount</th>
              </tr>
            </thead>
            <tbody>
              {entries.map((entry) => (
                <tr key={entry.id} className="border-t border-line">
                  <td className="py-3">{entry.occurred_on}</td>
                  <td className="capitalize">{entry.entry_type}</td>
                  <td className="capitalize">{entry.item}</td>
                  <td className="text-mist">
                    {entry.capture_label || entry.source}
                    {entry.payer_ref ? ` · ${entry.payer_ref}` : ""}
                  </td>
                  <td className="tabular text-right">{zmw(entry.amount)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </CardContent>
      </Card>
    </Shell>
  );
}
