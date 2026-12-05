/** Deterministic in-browser books for the stage demo. Fixed clock, seeded amounts. */

export const OFFLINE_CLOCK = "2026-12-05";
const STORAGE = "kwachabook.offline.snapshot";
const FLAG = "kwachabook.offline";

export type OfflineEntry = {
  id: string;
  entry_type: "sale" | "expense";
  item: string;
  amount: string;
  occurred_on: string;
  source: string;
  capture?: "auto" | "cash" | "statement" | "seed";
  capture_label?: string;
  payer_ref?: string;
  channel?: string;
  verified?: boolean;
  payment_simulated?: boolean;
};

export type OfflineSnapshot = {
  clock: string;
  business_name: string;
  full_name: string;
  area: string;
  regime: "turnover";
  entries: OfflineEntry[];
  messages: { id: string; direction: "inbound" | "outbound"; body: string }[];
  score: number;
  band: string;
  reasons: string[];
  tax: {
    label: string;
    month: string;
    turnover: string;
    estimated_tax: string;
    rate_percent: string;
    status: string;
    reference?: string;
  };
  forecast: {
    label: string;
    total: string;
    points: { day: number; point: number; low: number; high: number }[];
  };
  comparison: { declared_sales: string; mobile_money_evidence: string; match_rate: number; note: string };
  offer: { amount: string; term_days: number; message: string } | null;
  phase: "baseline" | "done";
};

function mulberry32(seed: number) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function iso(day: Date) {
  return day.toISOString().slice(0, 10);
}

function addDays(isoDay: string, delta: number) {
  const [year, month, day] = isoDay.split("-").map(Number);
  const date = new Date(Date.UTC(year, month - 1, day));
  date.setUTCDate(date.getUTCDate() + delta);
  return iso(date);
}

function money(value: number) {
  return value.toFixed(2);
}

function forecastFrom(nets: number[]) {
  const mean = nets.reduce((sum, value) => sum + value, 0) / nets.length;
  const points = Array.from({ length: 30 }, (_, index) => {
    const day = index + 1;
    const point = Math.round(mean * 100) / 100;
    const band = Math.round(Math.sqrt(day) * 12 * 100) / 100;
    return { day, point, low: Math.round((point - band) * 100) / 100, high: Math.round((point + band) * 100) / 100 };
  });
  const total = points.reduce((sum, point) => sum + point.point, 0);
  return {
    label: "Projection from recent sales and costs, with a wider band further out. Not a guarantee.",
    total: money(total),
    points,
  };
}

export function buildBaseline(): OfflineSnapshot {
  const rand = mulberry32(2026);
  const entries: OfflineEntry[] = [];
  const nets: number[] = [];
  for (let offset = 25; offset >= 1; offset -= 1) {
    const occurred_on = addDays(OFFLINE_CLOCK, -offset);
    const sale = 140 + Math.floor(rand() * 180);
    const cost = offset % 2 === 0 ? 40 + Math.floor(rand() * 50) : 0;
    entries.push({
      id: `sale-${occurred_on}`,
      entry_type: "sale",
      item: ["tomatoes", "cabbage", "rape", "onions"][offset % 4],
      amount: money(sale),
      occurred_on,
      source: "seed",
      capture: "seed",
      capture_label: "Opening book",
    });
    if (cost) {
      entries.push({
        id: `cost-${occurred_on}`,
        entry_type: "expense",
        item: "stock",
        amount: money(cost),
        occurred_on,
        source: "seed",
        capture: "seed",
        capture_label: "Opening book",
      });
    }
    nets.push(sale - cost);
  }
  const matched = entries.find((entry) => entry.entry_type === "sale");
  const evidence = matched ? Number(matched.amount) : 0;
  const declared = entries.filter((entry) => entry.entry_type === "sale").reduce((sum, entry) => sum + Number(entry.amount), 0);
  return {
    clock: OFFLINE_CLOCK,
    business_name: "Mwila's Vegetable Stand",
    full_name: "Mwila Phiri",
    area: "Soweto Market",
    regime: "turnover",
    entries,
    messages: [
      {
        id: "welcome",
        direction: "outbound",
        body: "KwachaBook: welcome. This inbox is the offline backup. No network was used.",
      },
    ],
    score: 71,
    band: "Steady",
    reasons: ["up because you recorded 25 of 30 days", "down because no sample tax payment is on record yet"],
    tax: {
      label: "SAMPLE illustrative turnover-tax rate for this prototype only. This is not the official current ZRA rate.",
      month: "November 2026",
      turnover: "0.00",
      estimated_tax: "0.00",
      rate_percent: "4.00",
      status: "open",
    },
    forecast: forecastFrom(nets),
    comparison: {
      declared_sales: money(declared),
      mobile_money_evidence: money(evidence),
      match_rate: declared ? evidence / declared : 0,
      note: "Offline sample: one seeded sale is treated as matched to a fictional Zamtel receipt.",
    },
    offer: null,
    phase: "baseline",
  };
}

export function runOfflineDemo(base?: OfflineSnapshot): OfflineSnapshot {
  const start = base ?? buildBaseline();
  const entries = [...start.entries];
  entries.push(
    {
      id: "momo-tomato",
      entry_type: "sale",
      item: "tomatoes",
      amount: "180.00",
      occurred_on: OFFLINE_CLOCK,
      source: "momo",
      capture: "auto",
      capture_label: "Auto-captured · Zamtel Money · simulated",
      payer_ref: "0971555001",
      channel: "zamtel",
      verified: true,
      payment_simulated: true,
    },
    { id: "voice-tomato", entry_type: "sale", item: "tomato", amount: "450.00", occurred_on: OFFLINE_CLOCK, source: "voice", capture: "cash", capture_label: "Cash · Voice" },
    { id: "voice-cabbage", entry_type: "sale", item: "cabbage", amount: "320.00", occurred_on: OFFLINE_CLOCK, source: "voice", capture: "cash", capture_label: "Cash · Voice" },
    { id: "voice-stock", entry_type: "expense", item: "stock", amount: "200.00", occurred_on: OFFLINE_CLOCK, source: "voice", capture: "cash", capture_label: "Cash · Voice" },
  );
  const november = entries.filter((entry) => entry.entry_type === "sale" && entry.occurred_on.startsWith("2026-11"));
  const turnover = november.reduce((sum, entry) => sum + Number(entry.amount), 0);
  const tax = Math.round(turnover * 0.04 * 100) / 100;
  const messages = [
    ...start.messages,
    {
      id: "daily",
      direction: "outbound" as const,
      body: `KwachaBook 05 Dec: Sales K950.00 (auto K180.00, cash K770.00). Costs K200.00. Net K750.00. 30d proj K${start.forecast.total}. Not a guarantee.`,
    },
    {
      id: "tax",
      direction: "outbound" as const,
      body: `KwachaBook SAMPLE turnover estimate for November 2026. Turnover K${money(turnover)}. Estimated tax K${money(tax)} at 4.00%. This is not an official ZRA assessment.`,
    },
    {
      id: "receipt",
      direction: "outbound" as const,
      body: "KwachaBook simulated receipt ZM-SIM-OFFLINE. Paid sample tax. This is not a ZRA receipt and no real wallet was debited.",
    },
  ];
  return {
    ...start,
    entries,
    messages,
    score: 84,
    band: "Strong",
    reasons: [
      "up because you recorded 26 of 30 days",
      "up because you paid your sample tax estimate",
      "up because 2% of recent sales were confirmed by a mobile-money provider",
    ],
    tax: {
      ...start.tax,
      turnover: money(turnover),
      estimated_tax: money(tax),
      status: "paid",
      reference: "ZM-SIM-OFFLINE",
    },
    offer: {
      amount: "1500.00",
      term_days: 30,
      message: "Simulated lender offer. This is not a real loan and the interest figure is a sample.",
    },
    phase: "done",
  };
}

export function offlineForced() {
  return process.env.NEXT_PUBLIC_OFFLINE_DEMO === "true";
}

export function readOfflineFlag() {
  if (typeof window === "undefined") return offlineForced();
  const stored = window.localStorage.getItem(FLAG);
  if (stored === null) return offlineForced();
  return stored === "1";
}

export function writeOfflineFlag(enabled: boolean) {
  window.localStorage.setItem(FLAG, enabled ? "1" : "0");
}

export function readSnapshot(): OfflineSnapshot {
  if (typeof window === "undefined") return buildBaseline();
  const raw = window.localStorage.getItem(STORAGE);
  if (!raw) return buildBaseline();
  try {
    return JSON.parse(raw) as OfflineSnapshot;
  } catch {
    return buildBaseline();
  }
}

export function writeSnapshot(snapshot: OfflineSnapshot) {
  window.localStorage.setItem(STORAGE, JSON.stringify(snapshot));
}
