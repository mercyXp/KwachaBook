import Link from "next/link";
import { FlagRule, Logo, PrototypeNote } from "@/components/brand";
import { HealthStrip } from "@/components/health";
import { ThemeToggle } from "@/components/theme-toggle";

const steps = [
  {
    n: "01",
    title: "Record",
    body: "When a customer pays by Zamtel Money, MTN MoMo, or Airtel Money, the receipt lands on the ledger by itself. USSD, SMS, and voice stay the path for cash. Mixed English, Bemba, and Nyanja text is expected.",
  },
  {
    n: "02",
    title: "Organise",
    body: "Speech-to-text and a parser turn “nagulisha tomato 450, bought stock 200” into ledger lines: type, item, amount in kwacha, date, and confidence. A daily SMS sums the day.",
  },
  {
    n: "03",
    title: "Comply",
    body: "At month end the book produces turnover and an estimated tax from an admin-set sample rate. The trader confirms and pays with simulated Zamtel mobile money. The receipt says it is simulated.",
  },
  {
    n: "04",
    title: "Grow",
    body: "A logistic-regression score explains itself in plain language. With consent, a simulated lender can see the score and make an offer. Nothing is sent to a real credit bureau.",
  },
];

export default function HomePage() {
  return (
    <div className="min-h-screen bg-ink">
      <header className="mx-auto flex max-w-6xl items-center justify-between px-4 py-5">
        <Logo className="h-12" />
        <div className="flex items-center gap-2">
          <ThemeToggle />
          <Link href="/login" className="rounded-full px-4 py-2 text-sm text-mist hover:text-paper">
            Sign in
          </Link>
          <Link href="/demo" className="rounded-full bg-accent px-4 py-2 text-sm font-semibold text-white">
            Mwila’s demo
          </Link>
        </div>
      </header>
      <FlagRule />
      <main className="mx-auto max-w-6xl px-4 py-12">
        <p data-testid="landing-prototype" className="mb-6 inline-flex rounded-full border border-accent/40 bg-accent/10 px-3 py-1 text-xs font-medium text-accent-text">
          Prototype · not an official ZRA or Zamtel product
        </p>
        <div className="grid items-center gap-10 lg:grid-cols-[1.1fr_0.9fr]">
          <div>
            <h1 className="max-w-xl text-4xl font-semibold tracking-tight text-paper sm:text-6xl">
              AI bookkeeping on any phone.
            </h1>
            <p className="mt-4 text-lg text-paper">Speak • Track • Grow</p>
            <p className="mt-4 max-w-xl text-base leading-7 text-mist">
              KwachaBook turns a market trader’s day — tomatoes at Soweto, braids in Kamwala, a tailor’s repairs, a youth side-business —
              into a ledger, a sample tax estimate, and a record a lender can actually read.
            </p>
            <div className="mt-8 flex flex-wrap gap-3">
              <Link href="/demo" className="rounded-full bg-accent px-5 py-3 text-sm font-semibold text-white">
                Launch the Soweto demo
              </Link>
              <Link href="/login" className="rounded-full border border-line px-5 py-3 text-sm font-semibold text-paper">
                Open the USSD phone
              </Link>
            </div>
          </div>
          <div className="rounded-3xl border border-line bg-panel p-6">
            <Logo className="mx-auto h-64 max-w-md justify-center" />
          </div>
        </div>

        <section className="mt-16 grid gap-4 md:grid-cols-2">
          {steps.map((step) => (
            <article key={step.n} className="rounded-2xl border border-line bg-panel p-5">
              <div className="text-xs font-semibold tracking-[0.2em] text-accent-text">{step.n}</div>
              <h2 className="mt-2 text-xl font-semibold">{step.title}</h2>
              <p className="mt-2 text-sm leading-6 text-mist">{step.body}</p>
            </article>
          ))}
        </section>

        <section className="mt-10 grid gap-4 md:grid-cols-3">
          {[
            ["Who it is for", "Market traders, kantemba shops, salons, tailors, and young people running a side-business."],
            ["What the model does", "Flags sudden drops and duplicate lines, then explains a 0–100 score from days recorded, sample tax payments, and how much of the sales volume a mobile-money provider confirmed."],
            ["What it does not do", "It does not file a real ZRA return, move real mobile money, or claim today’s official tax rate. Customer receipts in this build are simulated."],
          ].map(([title, body]) => (
            <article key={title} className="rounded-2xl border border-line p-5">
              <h2 className="font-semibold">{title}</h2>
              <p className="mt-2 text-sm leading-6 text-mist">{body}</p>
            </article>
          ))}
        </section>

        <HealthStrip />
        <div className="mt-10 max-w-3xl">
          <PrototypeNote />
          <p className="mt-3 text-sm leading-6 text-mist">
            Off-the-shelf speech models are weak in Bemba and Nyanja. Local-language voice is on the roadmap. Local-language text parsing works today in the rules engine, with an optional language model when an API key is set.
          </p>
        </div>
      </main>
    </div>
  );
}
