"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { useChartTheme } from "@/lib/chart-theme";
import { Wallets } from "@/components/wallets";
import { Shell } from "@/components/shell";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { monthName, shortDay, zmw } from "@/lib/format";
import { useOffline } from "@/lib/offline/context";
import type { OfflineSnapshot } from "@/lib/offline/engine";

type Overview = {
  trader: OverviewTrader;
  today: { sales: string; expenses: string; net: string };
  month: { sales: string; expenses: string; net: string };
  tax_preview: { estimated_tax: string; rate_percent: string; rate_label: string; year: number; month: number; status: string };
  tax_periods: { id: string; year: number; month: number; estimated_tax: string; status: string; rate_label: string; payment_ref: string | null }[];
  score: { score: number; band: string; reasons: { text: string; direction: string }[]; model_version: string; note: string } | null;
  daily: { date: string; sales: number; expenses: number }[];
  recent_entries: {
    id: string;
    entry_type: string;
    item: string;
    amount: string;
    occurred_on: string;
    source: string;
    capture?: string;
    capture_label?: string;
    payer_ref?: string | null;
    payment_simulated?: boolean;
  }[];
  capture?: { today: { auto: string; cash: string; statement: string } };
  tips: { id: string; body: string; source: string }[];
  anomalies: { id: string; title: string; detail: string; severity: string }[];
  offers: { id: string; amount: string; status: string; term_days: number; message: string; simulated: boolean }[];
  forecast?: { label: string; total_display?: string; total?: string; points: { day: number; point: number; low: number; high: number }[] };
  mobile_money?: { declared_sales: string; mobile_money_evidence: string; match_rate: number; note: string };
};

type OverviewTrader = { full_name: string; business_name: string | null; area: string | null; business_type: string | null; score_share_consent: boolean; tax_regime?: string };

export default function DashboardPage() {
  const offline = useOffline();
  const chart = useChartTheme();
  const { token } = useAuth();
  const [data, setData] = useState<Overview | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!token || offline.enabled) return;
    api<Overview>("/api/overview", {}, token)
      .then(setData)
      .catch((err: Error) => setError(err.message));
  }, [token, offline.enabled]);

  const latestBill = data?.tax_periods.find((period) => period.status !== "open");

  return (
    <Shell role="trader">
      {offline.enabled && <OfflineBooks snapshot={offline.snapshot} />}
      {!offline.enabled && !data && !error && <p className="text-sm text-mist">Loading the books…</p>}
      {!offline.enabled && error && <p className="text-sm text-status-danger">{error}</p>}
      {!offline.enabled && data && (
        <div className="space-y-6">
          <div>
            <h1 className="text-3xl font-semibold" data-testid="dash-name">
              {data.trader.business_name}
            </h1>
            <p className="mt-1 text-sm text-mist">
              {data.trader.full_name} · {data.trader.business_type} · {data.trader.area}
            </p>
          </div>
          {data.capture && (
            <Card data-testid="capture-split">
              <CardHeader>
                <CardTitle>How today’s sales arrived</CardTitle>
              </CardHeader>
              <CardContent>
                <div className="grid gap-4 sm:grid-cols-2">
                  <div>
                    <div className="text-xs text-mist">Auto-captured mobile money</div>
                    <div className="tabular text-2xl font-semibold" data-testid="dash-auto">
                      {zmw(data.capture.today.auto)}
                    </div>
                  </div>
                  <div>
                    <div className="text-xs text-mist">Cash · USSD, SMS, voice</div>
                    <div className="tabular text-2xl font-semibold" data-testid="dash-cash">
                      {zmw(data.capture.today.cash)}
                    </div>
                  </div>
                </div>
                <p className="mt-3 text-xs leading-5 text-mist">
                  Provider receipts post on their own. Cash is what you record. A simulated receipt stays labelled simulated.
                </p>
                <Link href="/pay" className="mt-3 inline-block text-xs text-accent-text">
                  Customer pays this stall
                </Link>
              </CardContent>
            </Card>
          )}
          <section className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <Stat label="Today’s sales" value={zmw(data.today.sales)} testid="dash-today" />
            <Stat label="This month’s turnover" value={zmw(data.month.sales)} />
            <Stat
              label={latestBill ? `Sample tax ${monthName(latestBill.year, latestBill.month)}` : "Running tax estimate"}
              value={zmw(latestBill ? latestBill.estimated_tax : data.tax_preview.estimated_tax)}
              hint={latestBill ? latestBill.status : `${data.tax_preview.rate_percent}% sample rate`}
            />
            <Stat label="KwachaBook score" value={data.score ? String(data.score.score) : "—"} hint={data.score?.band} testid="dash-score" />
          </section>
          <Card>
            <CardHeader>
              <CardTitle>Last 14 days, from the ledger</CardTitle>
            </CardHeader>
            <CardContent className="h-72">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data.daily.map((row) => ({ ...row, label: shortDay(row.date) }))}>
                  <CartesianGrid stroke={chart.grid} vertical={false} />
                  <XAxis dataKey="label" stroke={chart.axis} fontSize={12} tickLine={false} axisLine={false} />
                  <YAxis stroke={chart.axis} fontSize={12} tickLine={false} axisLine={false} />
                  <Tooltip
                    cursor={{ fill: "rgba(74,222,128,0.14)" }}
                    contentStyle={{ background: chart.tooltipBg, border: `1px solid ${chart.tooltipBorder}`, borderRadius: 12, color: chart.tooltipText }}
                    formatter={(value: number, name: string) => [zmw(value), name === "sales" ? "Sales" : "Costs"]}
                  />
                  <Bar dataKey="sales" fill={chart.sales} radius={[4, 4, 0, 0]} />
                  <Bar dataKey="expenses" fill={chart.expenses} radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </CardContent>
          </Card>
          <section className="grid gap-4 lg:grid-cols-2">
            <Card>
              <CardHeader className="flex flex-row items-center justify-between">
                <CardTitle>Recent entries</CardTitle>
                <Link href="/dashboard/ledger" className="text-xs text-accent-text">
                  Full ledger
                </Link>
              </CardHeader>
              <CardContent>
                <ul className="divide-y divide-line">
                  {data.recent_entries.map((entry) => (
                    <li key={entry.id} className="flex items-center justify-between gap-3 py-3 text-sm" data-testid="ledger-row" data-capture={entry.capture || entry.source}>
                      <div>
                        <div className="capitalize">{entry.item}</div>
                        <div className="text-xs text-mist">
                          {entry.occurred_on} · {entry.capture_label || entry.source}
                          {entry.payer_ref ? ` · ${entry.payer_ref}` : ""} · {entry.entry_type}
                        </div>
                      </div>
                      <div className="text-right">
                        <div className={entry.entry_type === "sale" ? "tabular text-paper" : "tabular text-mist"}>{zmw(entry.amount)}</div>
                        <Badge className="mt-1" tone={entry.capture === "auto" ? "default" : entry.payment_simulated ? "warning" : "neutral"}>
                          {entry.capture === "auto" ? "Auto" : entry.capture === "cash" ? "Cash" : entry.capture === "statement" ? "Statement" : "Book"}
                        </Badge>
                      </div>
                    </li>
                  ))}
                </ul>
              </CardContent>
            </Card>
            <div className="space-y-4">
              <Card>
                <CardHeader>
                  <CardTitle>Why the score moved</CardTitle>
                </CardHeader>
                <CardContent className="space-y-2">
                  {data.score?.reasons.map((reason) => (
                    <p key={reason.text} className="text-sm leading-6" data-testid="score-reason">
                      {reason.text}
                    </p>
                  ))}
                  <p className="text-xs text-mist">{data.score?.note}</p>
                  <Link href="/dashboard/score" className="text-xs text-accent-text">
                    Score detail
                  </Link>
                </CardContent>
              </Card>
              <Card>
                <CardHeader>
                  <CardTitle>Tip from your numbers</CardTitle>
                </CardHeader>
                <CardContent>
                  {data.tips[0] ? (
                    <>
                      <p className="text-sm leading-6">{data.tips[0].body}</p>
                      <Badge className="mt-3" tone="neutral">
                        {data.tips[0].source === "llm" ? "Language model" : "Rules assistant"}
                      </Badge>
                    </>
                  ) : (
                    <p className="text-sm text-mist">No tip yet. The demo and the score page can send one by SMS.</p>
                  )}
                </CardContent>
              </Card>
            </div>
          </section>
          {(data.anomalies.length > 0 || data.offers.length > 0) && (
            <section className="grid gap-4 md:grid-cols-2">
              {data.anomalies.map((flag) => (
                <Card key={flag.id}>
                  <CardHeader>
                    <CardTitle>{flag.title}</CardTitle>
                  </CardHeader>
                  <CardContent>
                    <Badge tone={flag.severity === "high" ? "danger" : "warning"}>{flag.severity}</Badge>
                    <p className="mt-3 text-sm leading-6 text-mist">{flag.detail}</p>
                  </CardContent>
                </Card>
              ))}
              {data.offers.map((offer) => (
                <Card key={offer.id}>
                  <CardHeader>
                    <CardTitle>Simulated offer {zmw(offer.amount)}</CardTitle>
                  </CardHeader>
                  <CardContent>
                    <Badge tone="success">{offer.status}</Badge>
                    <p className="mt-3 text-sm leading-6 text-mist">{offer.message}</p>
                  </CardContent>
                </Card>
              ))}
            </section>
          )}
          {data.forecast && (
            <Card>
              <CardHeader>
                <CardTitle>30-day cashflow projection · {data.forecast.total_display || data.forecast.total}</CardTitle>
              </CardHeader>
              <CardContent>
                <p className="mb-3 text-xs leading-5 text-status-warning">{data.forecast.label}</p>
                <div className="h-56">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={data.forecast.points.filter((point) => point.day % 2 === 0)}>
                      <CartesianGrid stroke={chart.grid} vertical={false} />
                      <XAxis dataKey="day" stroke={chart.axis} fontSize={12} tickLine={false} axisLine={false} />
                      <YAxis stroke={chart.axis} fontSize={12} tickLine={false} axisLine={false} />
                      <Tooltip contentStyle={{ background: chart.tooltipBg, border: `1px solid ${chart.tooltipBorder}`, color: chart.tooltipText }} />
                      <Bar dataKey="point" fill={chart.sales} radius={[4, 4, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </CardContent>
            </Card>
          )}
          {data.mobile_money && (
            <Card>
              <CardHeader>
                <CardTitle>Declared sales vs mobile-money evidence</CardTitle>
              </CardHeader>
              <CardContent>
                <p className="text-sm">Declared {zmw(data.mobile_money.declared_sales)}</p>
                <p className="text-sm">Statement receipts {zmw(data.mobile_money.mobile_money_evidence)}</p>
                <p className="mt-2 text-sm">Match rate {(data.mobile_money.match_rate * 100).toFixed(0)}%</p>
                <p className="mt-2 text-xs text-mist">{data.mobile_money.note}</p>
                <Link href="/statements" className="mt-3 inline-block text-xs text-accent-text">
                  Import a statement
                </Link>
              </CardContent>
            </Card>
          )}
          {token && <Wallets token={token} />}
          <p className="text-xs leading-5 text-mist">{latestBill?.rate_label || data.tax_preview.rate_label}</p>
        </div>
      )}
    </Shell>
  );
}

function OfflineBooks({ snapshot }: { snapshot: OfflineSnapshot }) {
  return (
    <div className="space-y-4">
      <p className="text-sm text-status-warning">Offline backup · stage clock {snapshot.clock}. These figures are not from the server.</p>
      <h1 className="text-3xl font-semibold" data-testid="dash-name">
        {snapshot.business_name}
      </h1>
      <p className="text-sm text-mist">
        {snapshot.full_name} · {snapshot.area} · turnover tax
      </p>
      <div className="grid gap-3 sm:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Score</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="text-3xl font-semibold" data-testid="dash-score">
              {snapshot.score}
            </div>
            <ul className="mt-2 text-sm">
              {snapshot.reasons.map((reason) => (
                <li key={reason}>{reason}</li>
              ))}
            </ul>
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle>Sample tax</CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-sm">{snapshot.tax.month}</p>
            <p className="tabular text-2xl">{zmw(snapshot.tax.estimated_tax)}</p>
            <p className="mt-2 text-xs text-mist">{snapshot.tax.label}</p>
          </CardContent>
        </Card>
      </div>
      <Card>
        <CardHeader>
          <CardTitle>Today’s lines</CardTitle>
        </CardHeader>
        <CardContent>
          <ul className="divide-y divide-line">
            {snapshot.entries
              .filter((entry) => entry.occurred_on === snapshot.clock)
              .map((entry) => (
                <li key={entry.id} className="flex items-center justify-between py-3 text-sm" data-testid="ledger-row" data-capture={entry.capture || entry.source}>
                  <div>
                    <div className="capitalize">{entry.item}</div>
                    <div className="text-xs text-mist">
                      {entry.capture_label || entry.source}
                      {entry.payer_ref ? ` · ${entry.payer_ref}` : ""}
                    </div>
                  </div>
                  <div className="tabular">{zmw(entry.amount)}</div>
                </li>
              ))}
          </ul>
          {snapshot.entries.every((entry) => entry.occurred_on !== snapshot.clock) && (
            <p className="text-sm text-mist">No lines for {snapshot.clock} yet. Run Mwila’s day to post a simulated customer payment and the cash voice note.</p>
          )}
        </CardContent>
      </Card>
      <p className="text-xs text-mist">{snapshot.forecast.label}</p>
    </div>
  );
}

function Stat({ label, value, hint, testid }: { label: string; value: string; hint?: string; testid?: string }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>{label}</CardTitle>
      </CardHeader>
      <CardContent>
        <div className="tabular text-2xl font-semibold" data-testid={testid}>
          {value}
        </div>
        {hint && <div className="mt-1 text-xs capitalize text-mist">{hint}</div>}
      </CardContent>
    </Card>
  );
}
