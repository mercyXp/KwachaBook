"use client";

import Link from "next/link";
import { CalendarClock, FileCheck2, Headphones, Shield, ShieldCheck, TrendingUp, Zap } from "lucide-react";
import { HealthStrip } from "@/components/health";
import { LandingHeader } from "@/components/landing/header";
import { LandingHero } from "@/components/landing/hero";
import { Reveal } from "@/components/landing/reveal";
import { LOGO_SRC } from "@/lib/logo";

const VALUES = [
  {
    title: "Secure",
    body: "Your books stay on this prototype account. It is not a bank, and it is not bank-grade security. Nothing is sent to a credit bureau unless you consent.",
    icon: ShieldCheck,
    wash: "bg-red-50 text-[#C8102E]",
    bar: "bg-[#C8102E]",
    edge: "from-[#C8102E] to-[#C8102E]",
  },
  {
    title: "Fast",
    body: "Cash takes a few taps on USSD, SMS, or voice. When a customer pays by mobile money, the sale posts on its own.",
    icon: Zap,
    wash: "bg-emerald-50 text-[#0F6B12]",
    bar: "bg-[#0F6B12]",
    edge: "from-[#0F6B12] to-[#8FCB7A]",
  },
  {
    title: "Reliable",
    body: "The sample tax, the score, and the daily SMS follow the same rules every time. A simulated receipt always says it is simulated.",
    icon: Headphones,
    wash: "bg-red-50 text-[#C8102E]",
    bar: "bg-[#C8102E]",
    edge: "from-[#C8102E] to-[#C8102E]",
  },
];

const STEPS = [
  {
    n: "01",
    title: "Record",
    body: "When a customer pays by Zamtel Money, MTN MoMo, or Airtel Money, the receipt lands on the ledger by itself. USSD, SMS, and voice stay the path for cash. Mixed English, Bemba, and Nyanja text is expected.",
    icon: FileCheck2,
    edge: "border-[#C8102E]",
    badge: "bg-red-50 text-[#C8102E]",
  },
  {
    n: "02",
    title: "Organise",
    body: "Speech-to-text and a parser turn “nagulisha tomato 450, bought stock 200” into ledger lines: type, item, amount in kwacha, date, and confidence. A daily SMS sums auto-captured money and cash.",
    icon: CalendarClock,
    edge: "border-[#0F6B12]",
    badge: "bg-emerald-50 text-[#0F6B12]",
  },
  {
    n: "03",
    title: "Comply",
    body: "At month end the book produces turnover and an estimated tax from an admin-set sample rate. The trader confirms and pays with simulated Zamtel mobile money. The receipt says it is simulated.",
    icon: Shield,
    edge: "border-[#C8102E]",
    badge: "bg-red-50 text-[#C8102E]",
  },
  {
    n: "04",
    title: "Grow",
    body: "A logistic-regression score explains itself in plain language. With consent, a simulated lender can see the score and make an offer. Nothing is sent to a real credit bureau.",
    icon: TrendingUp,
    edge: "border-[#0F6B12]",
    badge: "bg-emerald-50 text-[#0F6B12]",
  },
];

const PATHS = [
  { href: "/ussd", title: "USSD phone", body: "Cash sales on a basic phone. Dial the fictional *384*65# and choose 1 Sale. New traders can register there." },
  { href: "/sms", title: "SMS", body: "Text a mixed line, including Bemba and Nyanja words such as nagulisha and ndagula." },
  { href: "/voice", title: "Voice", body: "Use Mwila’s bundled sample. Local-language voice is still a roadmap item." },
  { href: "/pay", title: "Customer pays", body: "Simulate a Zamtel, MTN, or Airtel receipt landing without anyone typing the sale." },
];

export function Landing() {
  return (
    <div className="min-h-screen overflow-x-clip bg-white text-neutral-950">
      <LandingHeader />
      <main>
        <LandingHero />

        <section id="features" className="relative scroll-mt-24 overflow-hidden bg-white px-4 py-16 sm:py-20">
          <div className="pointer-events-none absolute -left-10 top-10 h-40 w-40 rounded-full bg-[#C8102E]/10 blur-3xl" />
          <div className="pointer-events-none absolute -right-8 bottom-0 h-40 w-40 rounded-full bg-[#0F6B12]/10 blur-3xl" />
          <div className="relative mx-auto grid max-w-6xl gap-4 md:grid-cols-3">
            {VALUES.map((card, index) => {
              const Icon = card.icon;
              return (
                <Reveal key={card.title} delay={index * 90}>
                  <article className="relative h-full overflow-hidden rounded-3xl border border-neutral-200 bg-white p-6 shadow-sm kb-lift">
                    <div className={`absolute inset-x-0 top-0 h-1 bg-gradient-to-r ${card.edge}`} />
                    <div className={`grid h-14 w-14 place-items-center rounded-full ${card.wash}`}>
                      <Icon size={22} />
                    </div>
                    <h2 className="mt-5 text-xl font-bold">{card.title}</h2>
                    <p className="mt-2 text-sm leading-6 text-neutral-600">{card.body}</p>
                    <div className={`mt-6 h-1 w-12 rounded-full ${card.bar}`} />
                  </article>
                </Reveal>
              );
            })}
          </div>
        </section>

        <section id="how" className="scroll-mt-24 bg-[#fbfbfb] px-4 py-16 sm:py-20">
          <div className="mx-auto max-w-6xl">
            <Reveal>
              <p className="text-xs font-semibold uppercase tracking-[0.18em] text-[#C8102E]">How it works</p>
              <h2 className="mt-2 text-3xl font-extrabold tracking-tight sm:text-4xl">From a sale to a score</h2>
            </Reveal>
            <div className="mt-8 grid gap-4 md:grid-cols-2">
              {STEPS.map((step, index) => {
                const Icon = step.icon;
                return (
                  <Reveal key={step.n} delay={index * 80}>
                    <article className={`relative h-full overflow-hidden rounded-3xl border border-neutral-200 border-l-8 bg-white p-5 shadow-sm kb-lift sm:p-6 ${step.edge}`}>
                      <div className="flex items-start justify-between gap-3">
                        <span className={`grid h-10 w-10 place-items-center rounded-full text-sm font-bold ${step.badge}`}>{step.n}</span>
                        <Icon className={step.n === "02" || step.n === "04" ? "text-[#0F6B12]" : "text-[#C8102E]"} size={22} />
                      </div>
                      <h3 className="mt-4 text-2xl font-bold">{step.title}</h3>
                      <p className="mt-2 text-sm leading-6 text-neutral-600">{step.body}</p>
                    </article>
                  </Reveal>
                );
              })}
            </div>
          </div>
        </section>

        <section id="about" className="scroll-mt-24 bg-white px-4 py-16 sm:py-20">
          <div className="mx-auto max-w-6xl">
            <Reveal>
              <p className="text-xs font-semibold uppercase tracking-[0.18em] text-[#C8102E]">About</p>
              <h2 className="mt-2 max-w-2xl text-3xl font-extrabold tracking-tight sm:text-4xl">A prototype for market traders, not a live rail</h2>
            </Reveal>
            <div className="mt-8 grid gap-4 md:grid-cols-3">
              {[
                ["Who it is for", "Market traders, kantemba shops, salons, tailors, and young people running a side-business."],
                ["What the model does", "It explains a 0–100 score from days recorded, sample tax payments, and how much of the sales volume a mobile-money provider confirmed."],
                ["What it does not do", "It does not file a real ZRA return, move real mobile money, or claim today’s official tax rate. Customer receipts in this build are simulated."],
              ].map(([title, body], index) => (
                <Reveal key={title} delay={index * 80}>
                  <article className="h-full rounded-3xl border border-neutral-200 bg-white p-5 shadow-sm kb-lift">
                    <h3 className="font-bold">{title}</h3>
                    <p className="mt-2 text-sm leading-6 text-neutral-600">{body}</p>
                  </article>
                </Reveal>
              ))}
            </div>
            <div className="mt-8 grid gap-4 sm:grid-cols-2">
              {PATHS.map((path, index) => (
                <Reveal key={path.href} delay={index * 70}>
                  <Link href={path.href} className="block h-full rounded-3xl border border-neutral-200 bg-white p-5 shadow-sm kb-lift">
                    <h3 className="font-bold text-[#C8102E]">{path.title}</h3>
                    <p className="mt-2 text-sm leading-6 text-neutral-600">{path.body}</p>
                  </Link>
                </Reveal>
              ))}
            </div>
            <div className="mt-8">
              <HealthStrip tone="light" />
            </div>
          </div>
        </section>

        <section className="bg-white px-4 py-12" data-testid="landing-disclaimer">
          <div className="mx-auto max-w-3xl space-y-4 text-center text-sm leading-7 text-neutral-600">
            <p>
              Independent prototype for the ZRA × Zamtel Innovation Challenge 2026. Not an official ZRA or Zamtel service. No partnership or endorsement is claimed. USSD delivery, SMS, mobile money, tax filing, and lender offers here are simulated.
            </p>
            <p>
              Off-the-shelf speech models are weak in Bemba and Nyanja. Local-language voice is on the roadmap. Local-language text parsing works today in the rules engine, with an optional language model when an API key is set.
            </p>
          </div>
        </section>
      </main>

      <footer id="contact" className="scroll-mt-24 bg-neutral-950 px-4 py-12 text-white">
        <div className="mx-auto grid max-w-6xl gap-10 md:grid-cols-[1.2fr_1fr_1fr_1fr]">
          <div>
            <div className="flex items-center gap-2">
              <img src={LOGO_SRC.dark} alt="" className="h-10 w-auto" />
              <span className="text-lg font-extrabold">
                Kwacha<span className="text-[#FF8C80]">Book</span>
              </span>
            </div>
            <p className="mt-3 max-w-xs text-sm leading-6 text-neutral-300">Speak • Track • Grow. Bookkeeping for Zambia’s informal traders, on any phone.</p>
          </div>
          <div>
            <h2 className="text-sm font-semibold">Product</h2>
            <ul className="mt-3 space-y-2 text-sm text-neutral-300">
              <li><a href="#features" className="hover:text-white">Features</a></li>
              <li><a href="#how" className="hover:text-white">How it works</a></li>
              <li><Link href="/ussd" className="hover:text-white">USSD phone</Link></li>
              <li><Link href="/pay" className="hover:text-white">Customer payment</Link></li>
            </ul>
          </div>
          <div>
            <h2 className="text-sm font-semibold">Demo</h2>
            <ul className="mt-3 space-y-2 text-sm text-neutral-300">
              <li><Link href="/demo" className="hover:text-white">Soweto demo</Link></li>
              <li><Link href="/demo?offline=1" className="hover:text-white">Offline demo</Link></li>
              <li><Link href="/login" className="hover:text-white">Sign in</Link></li>
              <li><Link href="/ussd" className="hover:text-white">Register on USSD</Link></li>
            </ul>
          </div>
          <div>
            <h2 className="text-sm font-semibold">About</h2>
            <ul className="mt-3 space-y-2 text-sm text-neutral-300">
              <li><a href="#about" className="hover:text-white">The prototype</a></li>
              <li><a href="#contact" className="hover:text-white">Contact</a></li>
              <li><Link href="/login" className="hover:text-white">Lender desk</Link></li>
            </ul>
            <p className="mt-4 text-sm leading-6 text-neutral-400">There is no support desk. This is a student prototype. Use a demo sign-in to look around.</p>
          </div>
        </div>
        <div className="mx-auto mt-10 max-w-6xl border-t border-white/10 pt-6 text-xs leading-5 text-neutral-400">
          <p>Independent prototype for the ZRA × Zamtel Innovation Challenge 2026. Not an official ZRA or Zamtel service.</p>
          <p className="mt-2">© 2026 KwachaBook.</p>
        </div>
      </footer>
    </div>
  );
}
