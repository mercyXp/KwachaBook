"use client";

import { useState } from "react";
import { Shell } from "@/components/shell";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { zmw } from "@/lib/format";

const samples = [
  { id: "airtel", label: "Airtel Money sample", file: "/samples/statements/airtel-sample.csv" },
  { id: "mtn", label: "MTN MoMo sample", file: "/samples/statements/mtn-sample.csv" },
  { id: "zamtel", label: "Zamtel sample", file: "/samples/statements/zamtel-sample.csv" },
];

type ImportResult = {
  provider: string;
  imported: number;
  duplicates: number;
  parser: string;
  note: string;
  comparison: { declared_sales: string; mobile_money_evidence: string; match_rate: number; note: string };
};

export default function StatementsPage() {
  const { token } = useAuth();
  const [result, setResult] = useState<ImportResult | null>(null);
  const [error, setError] = useState("");

  async function upload(file: Blob, filename: string) {
    if (!token) return;
    setError("");
    const form = new FormData();
    form.append("file", file, filename);
    try {
      setResult(await api<ImportResult>("/api/statements/import", { method: "POST", body: form }, token));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Import failed");
    }
  }

  return (
    <Shell role="trader">
      <h1 className="text-3xl font-semibold">Mobile-money statements</h1>
      <p className="mt-2 max-w-2xl text-sm leading-6 text-mist">
        Upload an Airtel Money, MTN MoMo, or Zamtel CSV. Column names are detected automatically. Customer receipts and costs are categorised, matched against sales you already typed so they are not counted twice, and compared with what you declared. The sample files are fictional.
      </p>
      <div className="mt-6 flex flex-wrap gap-2">
        {samples.map((sample) => (
          <Button
            key={sample.id}
            variant="outline"
            data-testid={`sample-${sample.id}`}
            onClick={async () => {
              const response = await fetch(sample.file);
              const blob = await response.blob();
              await upload(blob, `${sample.id}-sample.csv`);
            }}
          >
            {sample.label}
          </Button>
        ))}
        <label className="inline-flex h-11 cursor-pointer items-center rounded-full bg-magenta px-5 text-sm font-semibold text-white">
          Upload CSV
          <input
            type="file"
            accept=".csv,text/csv"
            className="hidden"
            onChange={(event) => {
              const file = event.target.files?.[0];
              if (file) void upload(file, file.name);
            }}
          />
        </label>
      </div>
      {error && <p className="mt-4 text-sm text-status-danger">{error}</p>}
      {result && (
        <Card className="mt-6 max-w-2xl" data-testid="statement-result">
          <CardHeader>
            <CardTitle>
              {result.provider} · {result.imported} new · {result.duplicates} already in the book
            </CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-sm">{result.note}</p>
            <p className="mt-3 text-sm">Declared {zmw(result.comparison.declared_sales)}</p>
            <p className="text-sm">Statement receipts {zmw(result.comparison.mobile_money_evidence)}</p>
            <p className="mt-2 text-sm">Match rate {(result.comparison.match_rate * 100).toFixed(0)}%</p>
            <p className="mt-2 text-xs text-mist">Categorised by the {result.parser === "llm" ? "language model" : "rules engine"}.</p>
          </CardContent>
        </Card>
      )}
    </Shell>
  );
}
