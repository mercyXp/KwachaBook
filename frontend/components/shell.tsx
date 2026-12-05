"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect } from "react";
import { Banknote, LayoutDashboard, MessageSquare, Mic, Phone, Shield, Sparkles } from "lucide-react";
import { BrandLink, FlagRule, PrototypeNote } from "@/components/brand";
import { ThemeToggle } from "@/components/theme-toggle";
import { Button } from "@/components/ui/button";
import { useAuth, type Account } from "@/lib/auth";
import { cn } from "@/lib/utils";

const traderLinks = [
  { href: "/dashboard", label: "Home", icon: LayoutDashboard },
  { href: "/ussd", label: "USSD", icon: Phone },
  { href: "/sms", label: "SMS", icon: MessageSquare },
  { href: "/voice", label: "Voice", icon: Mic },
  { href: "/pay", label: "Pay", icon: Banknote },
  { href: "/demo", label: "Demo", icon: Sparkles },
];

export function Shell({
  children,
  role,
}: {
  children: React.ReactNode;
  role?: Account["role"];
}) {
  const { user, ready, logout } = useAuth();
  const router = useRouter();
  const path = usePathname();

  useEffect(() => {
    if (!ready) return;
    if (!user) {
      router.replace("/login");
      return;
    }
    if (role && user.role !== role) {
      const dest = user.role === "lender" ? "/lender" : user.role === "admin" ? "/admin" : "/dashboard";
      router.replace(dest);
    }
  }, [ready, user, role, router]);

  if (!ready || !user || (role && user.role !== role)) {
    return <div className="grid min-h-screen place-items-center text-sm text-mist">Opening KwachaBook…</div>;
  }

  const links =
    user.role === "lender"
      ? [{ href: "/lender", label: "Portfolio", icon: Shield }]
      : user.role === "admin"
        ? [
            { href: "/admin", label: "ZRA view", icon: Shield },
            { href: "/demo", label: "Demo", icon: Sparkles },
            { href: "/ussd", label: "USSD", icon: Phone },
          ]
        : traderLinks;

  return (
    <div className="min-h-screen bg-ink">
      <header className="sticky top-0 z-20 border-b border-line bg-ink/90 backdrop-blur">
        <div className="mx-auto flex max-w-6xl items-center justify-between gap-4 px-4 py-3">
          <BrandLink />
          <nav className="hidden items-center gap-1 md:flex">
            {links.map((link) => (
              <Link
                key={link.href}
                href={link.href}
                className={cn(
                  "rounded-full px-3 py-2 text-sm text-mist hover:text-paper",
                  path === link.href && "bg-accent text-white hover:text-white",
                )}
              >
                {link.label}
              </Link>
            ))}
          </nav>
          <div className="flex items-center gap-3">
            <div className="hidden text-right sm:block">
              <div className="text-sm font-medium">{user.full_name}</div>
              <div className="text-xs text-mist">{user.area || user.role}</div>
            </div>
            <ThemeToggle />
            <Button variant="outline" size="sm" onClick={logout}>
              Sign out
            </Button>
          </div>
        </div>
        <FlagRule />
      </header>
      <main className="mx-auto max-w-6xl px-4 py-6 pb-28">{children}</main>
      <nav className="fixed inset-x-0 bottom-0 z-20 border-t border-line bg-ink md:hidden">
        <div className="grid grid-cols-6">
          {links.slice(0, 6).map((link) => {
            const Icon = link.icon;
            const active = path === link.href;
            return (
              <Link key={link.href} href={link.href} className={cn("flex flex-col items-center gap-1 py-2 text-[11px]", active ? "text-accent-text" : "text-mist")}>
                <Icon size={18} />
                {link.label}
              </Link>
            );
          })}
        </div>
      </nav>
      <footer className="mx-auto hidden max-w-6xl px-4 pb-8 md:block">
        <PrototypeNote compact />
      </footer>
    </div>
  );
}
