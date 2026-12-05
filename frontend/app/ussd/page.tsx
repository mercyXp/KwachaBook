"use client";

import { useState } from "react";
import { Shell } from "@/components/shell";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { LOGO_SRC } from "@/lib/logo";

const GATEWAY = process.env.NEXT_PUBLIC_GATEWAY_TOKEN || "kwachabook-demo-gateway";

type UssdResult = {
  response_type: "CON" | "END";
  message: string;
  session_status: string;
  state: string;
  session_id: string;
};

export default function UssdPage() {
  const { user, token } = useAuth();
  const [phone, setPhone] = useState(user?.phone || "0977001001");
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [screen, setScreen] = useState("KwachaBook\nSpeak • Track • Grow\n\nDial *384*65#");
  const [entry, setEntry] = useState("");
  const [meta, setMeta] = useState("No session");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function call(body: Record<string, string>) {
    const headers: Record<string, string> = { "X-Gateway-Token": GATEWAY };
    if (token) headers.Authorization = `Bearer ${token}`;
    return api<UssdResult>("/api/ussd", { method: "POST", headers, body: JSON.stringify(body) });
  }

  async function dial() {
    setError("");
    setBusy(true);
    const id = crypto.randomUUID();
    setSessionId(id);
    try {
      const result = await call({ session_id: id, phone_number: phone, input: "", service_code: "*384*65#" });
      show(result);
    } catch (err) {
      setError(err instanceof Error ? err.message : "USSD failed");
    } finally {
      setBusy(false);
    }
  }

  function show(result: UssdResult) {
    setScreen(result.message);
    setMeta(`${result.response_type} · ${result.session_status} · ${result.state}`);
    if (result.response_type === "END") setSessionId(null);
  }

  async function send(text: string) {
    if (!sessionId) {
      setError("Dial *384*65# first.");
      return;
    }
    if (busy) return;
    setBusy(true);
    setError("");
    try {
      const result = await call({ session_id: sessionId, phone_number: phone, input: text, service_code: "*384*65#" });
      show(result);
      setEntry("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "USSD failed");
    } finally {
      setBusy(false);
    }
  }

  const keys = ["1", "2", "3", "4", "5", "6", "7", "8", "9", "*", "0", "#"];

  return (
    <Shell>
      <div className="grid items-start gap-8 lg:grid-cols-[360px_1fr]">
        <div className="ussd-device mx-auto w-[320px] rounded-[2.2rem] border border-zinc-700 bg-zinc-950 p-4 shadow-glow" data-testid="ussd-phone">
          <div className="mx-auto mb-3 h-1.5 w-16 rounded-full bg-zinc-800" />
          <div className="overflow-hidden rounded-2xl border border-line bg-black">
            <div className="flex items-center gap-2 bg-accent px-3 py-2 text-xs font-semibold text-white">
              <img src={LOGO_SRC.mark} alt="" className="h-6 w-auto" />
              <span>KwachaBook</span>
            </div>
            <pre data-testid="ussd-screen" className="min-h-56 whitespace-pre-wrap px-3 py-3 font-mono text-[13px] leading-5 text-leaf">
              {screen}
            </pre>
          </div>
          <form
            className="mt-3 flex gap-2"
            onSubmit={(event) => {
              event.preventDefault();
              void send(entry);
            }}
          >
            <Input value={entry} onChange={(event) => setEntry(event.target.value)} placeholder="Reply" data-testid="ussd-input" className="font-mono" />
            <Button type="submit" data-testid="ussd-send" disabled={busy}>
              Send
            </Button>
          </form>
          <div className="mt-3 grid grid-cols-3 gap-2">
            {keys.map((key) => (
              <button
                key={key}
                type="button"
                className="h-12 rounded-full bg-zinc-900 text-lg text-white hover:bg-zinc-800"
                onClick={() => setEntry((current) => current + key)}
              >
                {key}
              </button>
            ))}
          </div>
          <div className="mt-3 grid grid-cols-3 gap-2 text-xs">
            <Button type="button" variant="outline" onClick={() => void send("0")}>
              Back
            </Button>
            <Button type="button" variant="secondary" onClick={() => void dial()} data-testid="ussd-dial">
              Dial
            </Button>
            <Button type="button" variant="outline" onClick={() => void send("00")}>
              Exit
            </Button>
          </div>
        </div>
        <div>
          <h1 className="text-3xl font-semibold">USSD phone</h1>
          <p className="mt-2 max-w-xl text-sm leading-6 text-mist">
            Cash sales and costs on a basic phone. Dial the fictional code *384*65#, then 1 Sale. Mobile-money payments post on their own and show under Today as Auto. The server keeps the menu, including back, cancel, invalid replies, and timeout. Zamtel is not connected.
          </p>
          <label className="mt-6 block max-w-xs text-sm">
            Phone number
            <Input className="mt-1" value={phone} onChange={(event) => setPhone(event.target.value)} data-testid="ussd-phone-input" />
          </label>
          <p className="mt-4 text-xs text-mist" data-testid="ussd-meta">
            {meta}
          </p>
          {error && <p className="mt-2 text-sm text-status-danger">{error}</p>}
          <Button
            className="mt-4"
            variant="outline"
            disabled={!sessionId}
            onClick={async () => {
              if (!sessionId) return;
              const headers: Record<string, string> = { "X-Gateway-Token": GATEWAY };
              if (token) headers.Authorization = `Bearer ${token}`;
              const result = await api<UssdResult>(`/api/ussd/sessions/${sessionId}/timeout`, { method: "POST", headers }, token);
              setScreen(result.message);
              setMeta("END · timed_out");
              setSessionId(null);
            }}
          >
            Simulate timeout
          </Button>
        </div>
      </div>
    </Shell>
  );
}
