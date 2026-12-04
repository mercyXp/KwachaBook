"use client";

import { createContext, useContext, useEffect, useState } from "react";
import {
  buildBaseline,
  readOfflineFlag,
  readSnapshot,
  runOfflineDemo,
  writeOfflineFlag,
  writeSnapshot,
  type OfflineSnapshot,
} from "@/lib/offline/engine";

type OfflineApi = {
  ready: boolean;
  enabled: boolean;
  snapshot: OfflineSnapshot;
  setEnabled: (value: boolean) => void;
  run: () => OfflineSnapshot;
  reset: () => OfflineSnapshot;
};

const OfflineContext = createContext<OfflineApi | null>(null);

export function OfflineProvider({ children }: { children: React.ReactNode }) {
  const [ready, setReady] = useState(false);
  const [enabled, setEnabledState] = useState(false);
  const [snapshot, setSnapshot] = useState<OfflineSnapshot>(buildBaseline());

  useEffect(() => {
    setEnabledState(readOfflineFlag());
    setSnapshot(readSnapshot());
    setReady(true);
  }, []);

  const api: OfflineApi = {
    ready,
    enabled,
    snapshot,
    setEnabled(value) {
      writeOfflineFlag(value);
      setEnabledState(value);
      if (value && !window.localStorage.getItem("kwachabook.offline.snapshot")) {
        const fresh = buildBaseline();
        writeSnapshot(fresh);
        setSnapshot(fresh);
      }
    },
    run() {
      const next = runOfflineDemo(buildBaseline());
      writeSnapshot(next);
      setSnapshot(next);
      return next;
    },
    reset() {
      const fresh = buildBaseline();
      writeSnapshot(fresh);
      setSnapshot(fresh);
      return fresh;
    },
  };

  return <OfflineContext.Provider value={api}>{children}</OfflineContext.Provider>;
}

export function useOffline() {
  const ctx = useContext(OfflineContext);
  if (!ctx) throw new Error("OfflineProvider missing");
  return ctx;
}
