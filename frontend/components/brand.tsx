import Link from "next/link";

export function Logo({ className = "h-14" }: { className?: string }) {
  return (
    <span className={`inline-flex items-center ${className}`}>
      <img src="/logo-dark.png" alt="KwachaBook — Speak • Track • Grow" className="logo-for-dark h-full w-auto" />
      <img src="/logo-light.png" alt="KwachaBook — Speak • Track • Grow" className="logo-for-light h-full w-auto" />
    </span>
  );
}

export function Wordmark() {
  return (
    <span className="text-lg font-semibold tracking-tight">
      <span className="text-paper">Kwacha</span>
      <span className="text-magenta">Book</span>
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
