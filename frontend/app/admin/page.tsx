"use client";

import { useEffect, useState } from "react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { useChartTheme } from "@/lib/chart-theme";
import { Shell } from "@/components/shell";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { zmw } from "@/lib/format";

type Overview = {
  trader_count: number;
  active_ussd_sessions: number;
  tax_rate: { rate_percent: string; label: string; vat_rate_percent?: string; vat_label?: string; vat_threshold_annual?: string; threshold_label?: string };
  compliant_traders: { name: string; area: string | null; business_type: string | null; estimated_tax: string; turnover: string; payment_ref: string | null; year: number; month: number }[];
  areas: { area: string; traders: number; turnover: string; average_score: number | null; traders_with_sample_tax_paid: number }[];
  anomalies: { id: string; title: string; detail: string; severity: string; trader_name?: string; area?: string; status: string }[];
  audit: { id: string; action: string; created_at: string | null; details: Record<string, unknown> }[];
  note: string;
};

export default function AdminPage() {
  const { token } = useAuth();
  const chart = useChartTheme();
  const [data, setData] = useState<Overview | null>(null);
  const [tab, setTab] = useState<"compliant" | "areas" | "flags" | "rate" | "audit">("compliant");
  const [percent, setPercent] = useState("4.00");
  const [vatPercent, setVatPercent] = useState("16.00");
  const [threshold, setThreshold] = useState("800000");
  const [message, setMessage] = useState("");

  async function load() {
    if (!token) return;
    const body = await api<Overview>("/api/admin/overview", {}, token);
    setData(body);
    setPercent(body.tax_rate.rate_percent);
    if (body.tax_rate.vat_rate_percent) setVatPercent(body.tax_rate.vat_rate_percent);
    if (body.tax_rate.vat_threshold_annual) setThreshold(body.tax_rate.vat_threshold_annual);
  }

  useEffect(() => {
    load().catch((err: Error) => setMessage(err.message));
  }, [token]);

  const tabs = [
    ["compliant", "Compliant"],
    ["areas", "Areas"],
    ["flags", "Flags"],
    ["rate", "Sample rate"],
    ["audit", "Audit"],
  ] as const;

  return (
    <Shell role="admin">
      <h1 className="text-3xl font-semibold">ZRA demo desk</h1>
      <p className="mt-2 max-w-3xl text-sm leading-6 text-mist">
        {data?.note} {data ? `${data.trader_count} traders · ${data.active_ussd_sessions} active USSD sessions.` : ""} This desk does not submit anything to the Zambia Revenue Authority.
      </p>
      <div className="mt-5 flex flex-wrap gap-2">
        {tabs.map(([id, label]) => (
          <button key={id} className={tab === id ? "rounded-full bg-magenta px-4 py-2 text-sm text-white" : "rounded-full border border-line px-4 py-2 text-sm text-mist"} onClick={() => setTab(id)}>
            {label}
          </button>
        ))}
        <Button
          variant="outline"
          onClick={async () => {
            if (!token) return;
            const result = await api<{ flags_touched: number }>("/api/admin/anomalies/scan", { method: "POST" }, token);
            setMessage(`Scan touched ${result.flags_touched} open flags.`);
            await load();
          }}
        >
          Scan anomalies
        </Button>
      </div>
      {message && <p className="mt-3 text-sm text-mist">{message}</p>}
      {data && tab === "compliant" && (
        <div className="mt-6 space-y-3">
          {data.compliant_traders.map((row) => (
            <Card key={`${row.name}-${row.payment_ref}`}>
              <CardContent className="flex items-center justify-between pt-5">
                <div>
                  <div className="font-medium">{row.name}</div>
                  <div className="text-xs text-mist">
                    {row.business_type} · {row.area} · {row.year}-{String(row.month).padStart(2, "0")}
                  </div>
                </div>
                <div className="text-right text-sm">
                  <div>{zmw(row.estimated_tax)} sample tax</div>
                  <div className="text-xs text-mist">{row.payment_ref}</div>
                </div>
              </CardContent>
            </Card>
          ))}
          {data.compliant_traders.length === 0 && <p className="text-sm text-mist">No simulated payments yet.</p>}
        </div>
      )}
      {data && tab === "areas" && (
        <Card className="mt-6">
          <CardHeader>
            <CardTitle>Anonymised turnover by area</CardTitle>
          </CardHeader>
          <CardContent className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.areas.map((area) => ({ ...area, turnover_number: Number(area.turnover) }))}>
                <CartesianGrid stroke={chart.grid} vertical={false} />
                <XAxis dataKey="area" stroke={chart.axis} fontSize={11} tickLine={false} axisLine={false} />
                <YAxis stroke={chart.axis} fontSize={12} tickLine={false} axisLine={false} />
                <Tooltip contentStyle={{ background: chart.tooltipBg, border: `1px solid ${chart.tooltipBorder}`, color: chart.tooltipText }} formatter={(value: number) => zmw(value)} />
                <Bar dataKey="turnover_number" fill={chart.sales} radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </CardContent>
        </Card>
      )}
      {data && tab === "flags" && (
        <div className="mt-6 space-y-3">
          {data.anomalies.map((flag) => (
            <Card key={flag.id}>
              <CardHeader className="flex flex-row items-center justify-between">
                <CardTitle>
                  {flag.title}
                  <span className="mt-1 block text-xs font-normal text-mist">
                    {flag.trader_name} · {flag.area}
                  </span>
                </CardTitle>
                <Badge tone={flag.severity === "high" ? "danger" : "warning"}>{flag.severity}</Badge>
              </CardHeader>
              <CardContent>
                <p className="text-sm leading-6 text-mist">{flag.detail}</p>
                <Button
                  className="mt-3"
                  variant="outline"
                  size="sm"
                  onClick={async () => {
                    if (!token) return;
                    await api(`/api/admin/anomalies/${flag.id}/dismiss`, { method: "POST" }, token);
                    await load();
                  }}
                >
                  Dismiss
                </Button>
              </CardContent>
            </Card>
          ))}
          {data.anomalies.length === 0 && <p className="text-sm text-mist">No open flags.</p>}
        </div>
      )}
      {data && tab === "rate" && (
        <Card className="mt-6 max-w-xl">
          <CardHeader>
            <CardTitle>Sample turnover rate</CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-sm leading-6 text-status-warning">{data.tax_rate.label}</p>
            {data.tax_rate.vat_label && <p className="mt-2 text-sm leading-6 text-status-warning">{data.tax_rate.vat_label}</p>}
            {data.tax_rate.threshold_label && <p className="mt-2 text-xs text-mist">{data.tax_rate.threshold_label}</p>}
            <form
              className="mt-4 flex gap-2"
              onSubmit={async (event) => {
                event.preventDefault();
                if (!token) return;
                await api("/api/admin/tax-rate", { method: "PUT", body: JSON.stringify({ rate_percent: percent }) }, token);
                setMessage("Sample rate updated. Bills already prepared keep the rate they were calculated with.");
                await load();
              }}
            >
              <Input value={percent} onChange={(event) => setPercent(event.target.value)} />
              <Button type="submit">Save turnover %</Button>
            </form>
            <form
              className="mt-3 flex gap-2"
              onSubmit={async (event) => {
                event.preventDefault();
                if (!token) return;
                await api("/api/admin/tax-rate", { method: "PUT", body: JSON.stringify({ rate_percent: vatPercent, regime: "vat" }) }, token);
                setMessage("Sample VAT rate updated. It is still not an official ZRA rate.");
                await load();
              }}
            >
              <Input value={vatPercent} onChange={(event) => setVatPercent(event.target.value)} />
              <Button type="submit" variant="outline">
                Save VAT %
              </Button>
            </form>
            <form
              className="mt-3 flex gap-2"
              onSubmit={async (event) => {
                event.preventDefault();
                if (!token) return;
                await api("/api/admin/tax-threshold", { method: "PUT", body: JSON.stringify({ annual_turnover: threshold }) }, token);
                setMessage("Sample VAT-registration threshold updated.");
                await load();
              }}
            >
              <Input value={threshold} onChange={(event) => setThreshold(event.target.value)} />
              <Button type="submit" variant="outline">
                Save threshold
              </Button>
            </form>
          </CardContent>
        </Card>
      )}
      {data && tab === "audit" && (
        <ul className="mt-6 space-y-2 text-sm">
          {data.audit.map((row) => (
            <li key={row.id} className="rounded-xl border border-line px-4 py-3">
              <div className="font-medium">{row.action}</div>
              <div className="text-xs text-mist">{row.created_at}</div>
            </li>
          ))}
        </ul>
      )}
    </Shell>
  );
}
