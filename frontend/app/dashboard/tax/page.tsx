"use client";

import { useEffect, useState } from "react";
import { Shell } from "@/components/shell";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { monthName, zmw } from "@/lib/format";

type TaxView = {
  preview: {
    year: number;
    month: number;
    turnover: string;
    estimated_tax: string;
    rate_percent: string;
    rate_label: string;
    note: string;
    regime?: string;
    smart_invoice?: boolean;
    smart_invoice_note?: string | null;
    threshold_label?: string;
  };
  periods: { id: string; year: number; month: number; turnover: string; estimated_tax: string; status: string; rate_percent: string; rate_label: string; payment_ref: string | null }[];
};

export default function TaxPage() {
  const { token } = useAuth();
  const [data, setData] = useState<TaxView | null>(null);
  const [note, setNote] = useState("");

  async function load() {
    if (!token) return;
    setData(await api<TaxView>("/api/tax", {}, token));
  }

  useEffect(() => {
    load().catch((err: Error) => setNote(err.message));
  }, [token]);

  return (
    <Shell role="trader">
      <h1 className="text-3xl font-semibold">Sample tax</h1>
      {data && (
        <div className="mt-6 space-y-4">
          <Card>
            <CardHeader>
              <CardTitle>This month is still open</CardTitle>
            </CardHeader>
            <CardContent>
              <p className="tabular text-2xl">{zmw(data.preview.estimated_tax)}</p>
              <p className="mt-2 text-sm text-mist">
                {monthName(data.preview.year, data.preview.month)} turnover {zmw(data.preview.turnover)} at {data.preview.rate_percent}%. {data.preview.note}
              </p>
              <p className="mt-3 text-xs leading-5 text-status-warning">{data.preview.rate_label}</p>
              {data.preview.regime && <p className="mt-2 text-sm">Regime: {data.preview.regime === "vat" ? "VAT-registered" : "Turnover tax"}</p>}
              {data.preview.smart_invoice && (
                <div className="mt-3 space-y-3">
                  <p className="text-sm text-mist">{data.preview.smart_invoice_note}</p>
                  <Button
                    variant="outline"
                    onClick={async () => {
                      if (!token) return;
                      const preview = await api<{ reference: string; note: string; simulated: boolean }>("/api/tax/vsdc-preview", { method: "POST" }, token);
                      setNote(`${preview.note} Reference ${preview.reference}.`);
                    }}
                  >
                    Preview simulated Smart Invoice
                  </Button>
                </div>
              )}
              {data.preview.threshold_label && <p className="mt-3 text-xs text-mist">{data.preview.threshold_label}</p>}
            </CardContent>
          </Card>
          {data.periods.map((period) => (
            <Card key={period.id}>
              <CardHeader className="flex flex-row items-center justify-between">
                <CardTitle>{monthName(period.year, period.month)}</CardTitle>
                <Badge tone={period.status === "paid" ? "success" : "warning"}>{period.status.replaceAll("_", " ")}</Badge>
              </CardHeader>
              <CardContent>
                <p className="text-sm text-mist">Turnover {zmw(period.turnover)}</p>
                <p className="tabular mt-1 text-xl">{zmw(period.estimated_tax)}</p>
                {period.payment_ref && <p className="mt-2 text-sm">Receipt {period.payment_ref} · simulated</p>}
                {period.status !== "paid" && (
                  <Button
                    className="mt-4"
                    onClick={async () => {
                      if (!token) return;
                      const result = await api<{ reference: string }>("/api/tax/pay", { method: "POST" }, token);
                      setNote(`Simulated receipt ${result.reference}. No wallet was debited.`);
                      await load();
                    }}
                  >
                    Pay with simulated Zamtel mobile money
                  </Button>
                )}
              </CardContent>
            </Card>
          ))}
          {note && <p className="text-sm text-mist">{note}</p>}
        </div>
      )}
    </Shell>
  );
}
