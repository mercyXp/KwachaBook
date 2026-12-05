"use client";

import { useEffect, useState } from "react";
import { Shell } from "@/components/shell";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";

type Score = {
  score: number;
  band: string;
  model_version: string;
  note: string;
  reasons: { feature: string; direction: string; text: string; contribution: number }[];
  features: Record<string, number>;
};

export default function ScorePage() {
  const { token, user } = useAuth();
  const [score, setScore] = useState<Score | null>(null);
  const [consent, setConsent] = useState(false);
  const [message, setMessage] = useState("");

  useEffect(() => {
    if (!token) return;
    setConsent(Boolean(user?.score_share_consent));
    api<Score>("/api/score", {}, token).then(setScore).catch((err: Error) => setMessage(err.message));
  }, [token, user]);

  return (
    <Shell role="trader">
      <h1 className="text-3xl font-semibold">Credit score</h1>
      {score && (
        <div className="mt-6 grid gap-4 lg:grid-cols-[0.8fr_1.2fr]">
          <Card>
            <CardContent className="pt-8">
              <div className="tabular text-6xl font-semibold text-accent-text" data-testid="score-value">
                {score.score}
              </div>
              <div className="mt-2 text-lg">{score.band}</div>
              <p className="mt-4 text-xs leading-5 text-mist">{score.note}</p>
              <p className="mt-2 text-xs text-mist">Model {score.model_version}</p>
            </CardContent>
          </Card>
          <Card>
            <CardHeader>
              <CardTitle>Plain-language reasons</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              {score.reasons.map((reason) => (
                <div key={reason.feature} className="rounded-xl border border-line px-4 py-3">
                  <Badge tone={reason.direction === "up" ? "success" : "warning"}>{reason.direction}</Badge>
                  <p className="mt-2 text-sm">{reason.text}</p>
                </div>
              ))}
              <div className="flex flex-wrap gap-2 pt-2">
                <Button
                  variant="outline"
                  onClick={async () => {
                    if (!token) return;
                    setScore(await api<Score>("/api/score/recompute", { method: "POST" }, token));
                  }}
                >
                  Recompute
                </Button>
                <Button
                  onClick={async () => {
                    if (!token) return;
                    const next = !consent;
                    await api("/api/score/consent", { method: "POST", body: JSON.stringify({ share: next }) }, token);
                    setConsent(next);
                    setMessage(next ? "Lenders on this prototype can now see the score." : "Sharing is off.");
                  }}
                >
                  {consent ? "Stop sharing" : "Share with lenders"}
                </Button>
                <Button
                  variant="secondary"
                  onClick={async () => {
                    if (!token) return;
                    const tip = await api<{ body: string }>("/api/tips/generate", { method: "POST" }, token);
                    setMessage(tip.body);
                  }}
                >
                  Text me a tip
                </Button>
              </div>
              {message && <p className="text-sm text-mist">{message}</p>}
            </CardContent>
          </Card>
        </div>
      )}
    </Shell>
  );
}
