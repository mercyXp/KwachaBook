"use client";

import { createContext, useContext, useEffect, useMemo, useState } from "react";
import { api } from "@/lib/api";

export type Account = {
  id: string;
  role: "trader" | "lender" | "admin";
  full_name: string;
  phone: string;
  email: string | null;
  business_name: string | null;
  business_type: string | null;
  area: string | null;
  district: string | null;
  score_share_consent: boolean;
  tpin?: string | null;
};

type AuthState = {
  user: Account | null;
  token: string | null;
  ready: boolean;
  login: (identifier: string, password: string) => Promise<Account>;
  demo: (persona: "trader" | "lender" | "admin") => Promise<Account>;
  logout: () => void;
};

const AuthContext = createContext<AuthState | null>(null);
const STORAGE = "kwachabook.token";

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [token, setToken] = useState<string | null>(null);
  const [user, setUser] = useState<Account | null>(null);
  const [ready, setReady] = useState(false);

  useEffect(() => {
    const saved = window.localStorage.getItem(STORAGE);
    if (!saved) {
      setReady(true);
      return;
    }
    setToken(saved);
    api<Account>("/api/auth/me", {}, saved)
      .then(setUser)
      .catch(() => {
        window.localStorage.removeItem(STORAGE);
        setToken(null);
      })
      .finally(() => setReady(true));
  }, []);

  const value = useMemo<AuthState>(
    () => ({
      user,
      token,
      ready,
      async login(identifier, password) {
        const result = await api<{ access_token: string; user: Account }>("/api/auth/login", {
          method: "POST",
          body: JSON.stringify({ identifier, password }),
        });
        window.localStorage.setItem(STORAGE, result.access_token);
        setToken(result.access_token);
        setUser(result.user);
        return result.user;
      },
      async demo(persona) {
        const result = await api<{ access_token: string; user: Account }>("/api/auth/demo", {
          method: "POST",
          body: JSON.stringify({ persona }),
        });
        window.localStorage.setItem(STORAGE, result.access_token);
        setToken(result.access_token);
        setUser(result.user);
        return result.user;
      },
      logout() {
        window.localStorage.removeItem(STORAGE);
        setToken(null);
        setUser(null);
      },
    }),
    [ready, token, user],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("AuthProvider missing");
  return ctx;
}
