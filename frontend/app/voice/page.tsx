"use client";

import { useRef, useState } from "react";
import { Shell } from "@/components/shell";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/input";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { zmw } from "@/lib/format";

type VoiceResult = {
  transcript: string;
  speech_provider: string;
  speech_simulated: boolean;
  speech_note: string;
  parser: string;
  note: string;
  entries: { entry_type: string; item: string; amount: string; confidence: string | null }[];
};

export default function VoicePage() {
  const { token } = useAuth();
  const [result, setResult] = useState<VoiceResult | null>(null);
  const [error, setError] = useState("");
  const [recording, setRecording] = useState(false);
  const [typed, setTyped] = useState("");
  const recorder = useRef<MediaRecorder | null>(null);
  const chunks = useRef<Blob[]>([]);

  async function upload(file: Blob, filename: string) {
    if (!token) return;
    setError("");
    const form = new FormData();
    form.append("file", file, filename);
    try {
      setResult(await api<VoiceResult>("/api/voice/transcribe", { method: "POST", body: form }, token));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Voice failed");
    }
  }

  return (
    <Shell>
      <h1 className="text-3xl font-semibold">Voice note</h1>
      <p className="mt-2 max-w-2xl text-sm leading-6 text-mist">
        The bundled Soweto clip always transcribes, because it is a labelled sample. Your own recording uses the speech API when a key is set. Without a key, type the words instead — that path is text, not speech. Bemba and Nyanja voice recognition is a roadmap item.
      </p>
      <div className="mt-6 flex flex-wrap gap-3">
        <Button
          data-testid="voice-sample"
          onClick={async () => {
            const response = await fetch("/samples/mwila-soweto.wav");
            const blob = await response.blob();
            await upload(blob, "mwila-soweto.wav");
          }}
        >
          Use Mwila’s sample
        </Button>
        <label className="inline-flex h-11 cursor-pointer items-center rounded-full border border-line px-5 text-sm font-semibold">
          Upload audio
          <input
            type="file"
            accept="audio/*"
            className="hidden"
            onChange={(event) => {
              const file = event.target.files?.[0];
              if (file) void upload(file, file.name);
            }}
          />
        </label>
        <Button
          variant="outline"
          onClick={async () => {
            if (recording && recorder.current) {
              recorder.current.stop();
              setRecording(false);
              return;
            }
            const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
            const media = new MediaRecorder(stream);
            chunks.current = [];
            media.ondataavailable = (event) => chunks.current.push(event.data);
            media.onstop = () => {
              stream.getTracks().forEach((track) => track.stop());
              void upload(new Blob(chunks.current, { type: media.mimeType || "audio/webm" }), "recording.webm");
            };
            recorder.current = media;
            media.start();
            setRecording(true);
          }}
        >
          {recording ? "Stop and transcribe" : "Record"}
        </Button>
      </div>
      {error && (
        <div className="mt-4 max-w-2xl rounded-2xl border border-amber-700/40 bg-amber-950/30 p-4 text-sm text-amber-100">{error}</div>
      )}
      <form
        className="mt-6 max-w-2xl space-y-3"
        onSubmit={async (event) => {
          event.preventDefault();
          if (!token) return;
          setError("");
          const parsed = await api<VoiceResult>("/api/ledger/text", { method: "POST", body: JSON.stringify({ text: typed, channel: "manual" }) }, token);
          setResult({ ...parsed, transcript: typed, speech_provider: "not used", speech_simulated: false, speech_note: "Typed by hand. This did not go through speech-to-text." });
        }}
      >
        <Textarea value={typed} onChange={(event) => setTyped(event.target.value)} placeholder="Or type it: nagulisha tomato 450" />
        <Button type="submit" variant="secondary">
          Parse typed text
        </Button>
      </form>
      {result && (
        <div className="mt-6 max-w-2xl space-y-3" data-testid="voice-result">
          <div className="flex flex-wrap gap-2">
            <Badge tone={result.speech_simulated ? "warning" : "success"}>{result.speech_provider}</Badge>
            <Badge tone="neutral">parser: {result.parser}</Badge>
          </div>
          <p className="text-lg">“{result.transcript}”</p>
          <p className="text-xs text-mist">{result.speech_note}</p>
          <ul className="divide-y divide-line rounded-2xl border border-line">
            {result.entries.map((entry, index) => (
              <li key={index} className="flex items-center justify-between px-4 py-3 text-sm">
                <span className="capitalize">
                  {entry.entry_type} · {entry.item}
                </span>
                <span className="tabular">{zmw(entry.amount)}</span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </Shell>
  );
}
