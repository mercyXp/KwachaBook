import Link from "next/link";
import { LOGO_SRC } from "@/lib/logo";

export function Logo({ className = "h-14" }: { className?: string }) {
  return (
    <span className={`inline-flex items-center ${className}`}>
      <img src={LOGO_SRC.dark} alt="KwachaBook — Speak • Track • Grow" className="logo-for-dark h-full w-auto" />
      <img src={LOGO_SRC.light} alt="KwachaBook — Speak • Track • Grow" className="logo-for-light h-full w-auto" />
    </span>
  );
}

export function FlagRule() {
  return (
    <div aria-hidden="true">
      <div className="h-0.5 bg-accent" />
      <div className="h-px bg-leaf" />
    </div>
  );
}

export function Wordmark() {
  return (
    <span className="text-lg font-semibold tracking-tight">
      <span className="text-paper">Kwacha</span>
      <span className="text-accent-text">Book</span>
    </span>
  );
}

export function PrototypeNote({ compact = false }: { compact?: boolean }) {
  return (
    <p className={compact ? "text-xs leading-5 text-mist" : "text-sm leading-6 text-mist"}>
      Independent prototype for the ZRA × Zamtel Innovation Challenge 2026. Not an official ZRA or Zamtel service.
      No partnership or endorsement is claimed. USSD delivery, SMS, mobile money, tax filing, and lender offers here are simulated.
    </p>
  );
}

export function BrandLink() {
  return (
    <Link href="/" className="flex items-center gap-2">
      <Logo className="h-10" />
    </Link>
  );
}
