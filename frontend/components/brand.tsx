import Link from "next/link";

export function Logo({ className = "h-14 w-auto" }: { className?: string }) {
  return <img src="/logo.png" alt="KwachaBook — Speak • Track • Grow" className={className} />;
}

export function Wordmark() {
  return (
    <span className="text-lg font-semibold tracking-tight">
      <span className="text-white">Kwacha</span>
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
      <img src="/logo.png" alt="" className="h-10 w-auto" />
    </Link>
  );
}
