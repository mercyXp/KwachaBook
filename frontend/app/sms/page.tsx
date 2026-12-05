"use client";

import { useEffect, useState } from "react";
import { Shell } from "@/components/shell";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/input";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";

type Message = { id: string; direction: string; body: string; sender_name: string; simulated: boolean; created_at: string | null };

export default function SmsPage() {
  const { token, user } = useAuth();
  const [messages, setMessages] = useState<Message[]>([]);
  const [body, setBody] = useState("nagulisha tomato 450, bought stock 200");
  const [error, setError] = useState("");

  async function load() {
    if (!token || !user) return;
    const thread = await api<{ messages: Message[] }>(`/api/sms/thread?phone=${encodeURIComponent(user.phone)}`, {}, token);
    setMessages(thread.messages);
  }

  useEffect(() => {
    load().catch((err: Error) => setError(err.message));
  }, [token, user]);

  return (
    <Shell>
      <div className="grid gap-8 lg:grid-cols-[420px_1fr]">
        <div className="rounded-[2rem] border border-line bg-panel p-4">
          <div className="rounded-2xl border border-line bg-ink">
            <div className="border-b border-line px-4 py-3">
              <div className="text-xs text-accent-text">Messages</div>
              <div className="font-semibold">KwachaBook</div>
              <div className="text-xs text-mist">{user?.phone} · simulated SMS</div>
            </div>
            <div className="flex min-h-80 flex-col gap-3 px-3 py-4" data-testid="sms-thread">
              {messages.map((message) => (
                <div key={message.id} className={message.direction === "outbound" ? "max-w-[90%] self-start" : "max-w-[90%] self-end"}>
                  <div className="mb-1 text-[11px] text-accent-text">{message.direction === "outbound" ? "KwachaBook" : "You"}</div>
                  <div className={message.direction === "outbound" ? "rounded-2xl rounded-tl-sm border border-line bg-panel px-3 py-2 text-sm leading-6 text-paper" : "rounded-2xl rounded-tr-sm bg-accent px-3 py-2 text-sm leading-6 text-white"}>
                    {message.body}
                  </div>
                </div>
              ))}
              {messages.length === 0 && <p className="text-sm text-mist">No messages yet.</p>}
            </div>
          </div>
        </div>
        <div>
          <h1 className="text-3xl font-semibold">SMS inbox</h1>
          <p className="mt-2 max-w-xl text-sm leading-6 text-mist">
            Send a sale the way a trader would text it. The parser writes the ledger and KwachaBook replies. Outbound messages are stored. The handset and the gateway are simulated.
          </p>
          <form
            className="mt-6 space-y-3"
            onSubmit={async (event) => {
              event.preventDefault();
              if (!token) return;
              setError("");
              try {
                await api("/api/sms/inbound", { method: "POST", body: JSON.stringify({ body }) }, token);
                setBody("");
                await load();
              } catch (err) {
                setError(err instanceof Error ? err.message : "SMS failed");
              }
            }}
          >
            <Textarea value={body} onChange={(event) => setBody(event.target.value)} data-testid="sms-body" />
            <Button type="submit" data-testid="sms-send">
              Send SMS
            </Button>
          </form>
          {error && <p className="mt-3 text-sm text-status-danger">{error}</p>}
        </div>
      </div>
    </Shell>
  );
}
