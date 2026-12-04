export function zmw(value: string | number | null | undefined) {
  const number = typeof value === "string" ? Number(value) : value ?? 0;
  if (!Number.isFinite(number)) return "K0.00";
  return `K${number.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
}

export function monthName(year: number, month: number) {
  return new Date(year, month - 1, 1).toLocaleString("en-GB", { month: "long", year: "numeric" });
}

export function shortDay(iso: string) {
  const [year, month, day] = iso.split("-").map(Number);
  return new Date(year, month - 1, day).toLocaleString("en-GB", { day: "numeric", month: "short" });
}
