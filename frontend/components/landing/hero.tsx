"use client";

import Link from "next/link";
import { useEffect, useRef } from "react";
import { BarChart3, Mic, Play, ShieldCheck, Smartphone, Zap } from "lucide-react";
import { LOGO_SRC } from "@/lib/logo";

function HeroCurve() {
  return (
    <svg viewBox="0 0 900 760" className="h-full w-full" aria-hidden="true">
      <path d="M180 0C420 40 560 160 500 360C440 560 640 700 920 620L920 0Z" fill="#C8102E" />
      <path d="M280 0C500 90 640 230 560 430C490 610 720 760 960 640L960 0Z" fill="#111111" />
      <path d="M620 80C760 140 820 260 760 390C700 520 860 600 980 520" fill="none" stroke="#0F6B12" strokeWidth="18" strokeLinecap="round" opacity="0.85" />
    </svg>
  );
}

function PhoneMock() {
  return (
    <div className="relative mx-auto w-[220px] sm:w-[250px]">
      <div className="rounded-[2rem] border-[8px] border-neutral-950 bg-white shadow-[0_24px_60px_rgba(0,0,0,0.28)]">
        <div className="mx-auto mt-2 h-4 w-20 rounded-full bg-neutral-950" />
        <div className="px-5 pb-8 pt-5 text-center">
          <img src={LOGO_SRC.light} alt="" className="mx-auto h-24 w-auto sm:h-28" />
          <div className="mt-1 text-lg font-extrabold tracking-tight text-neutral-950">
            Kwacha<span className="text-[#C8102E]">Book</span>
          </div>
          <p className="mt-6 text-sm font-semibold leading-5 text-neutral-800">
            Smarter Books.
            <br />
            Stronger Business.
          </p>
          <div className="mx-auto mt-3 h-0.5 w-16 rounded-full bg-[#C8102E]" />
        </div>
      </div>
    </div>
  );
}

const FLOATS = [
  { title: "Speak", body: "Your Records", icon: Mic, className: "kb-float left-0 top-6 sm:left-2 lg:-left-6" },
  { title: "Track", body: "Your Growth", icon: BarChart3, className: "kb-float-late right-0 top-16 sm:right-1 lg:-right-8" },
  { title: "Get", body: "Trusted Reports", icon: ShieldCheck, className: "kb-float-later bottom-2 right-2 sm:bottom-8 lg:-right-4" },
];

export function LandingHero() {
  const curve = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const node = curve.current;
    if (!node) return;
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    let frame = 0;
    const onScroll = () => {
      if (frame) return;
      frame = window.requestAnimationFrame(() => {
        const shift = Math.min(window.scrollY * 0.12, 56);
        node.style.transform = `translate3d(0, ${shift}px, 0)`;
        frame = 0;
      });
    };
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => {
      window.removeEventListener("scroll", onScroll);
      if (frame) window.cancelAnimationFrame(frame);
    };
  }, []);

  function watchHow() {
    const node = document.getElementById("how");
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    node?.scrollIntoView({ behavior: reduce ? "auto" : "smooth", block: "start" });
  }

  return (
    <section id="top" className="relative scroll-mt-24 overflow-hidden bg-white">
      <div className="pointer-events-none absolute -left-16 top-24 h-56 w-56 rounded-full bg-[#C8102E]/10 blur-3xl" />
      <div className="pointer-events-none absolute right-[18%] top-10 hidden h-48 w-48 rounded-full bg-[#0F6B12]/10 blur-3xl lg:block" />
      <div ref={curve} className="pointer-events-none absolute inset-x-0 bottom-0 top-[46%] sm:top-[42%] lg:inset-y-0 lg:left-[38%] lg:right-[-8%] lg:top-0">
        <HeroCurve />
      </div>
      <div className="relative mx-auto grid max-w-6xl items-center gap-10 px-4 py-12 sm:py-16 lg:grid-cols-[1.05fr_0.95fr] lg:py-20">
        <div>
          <p data-testid="landing-prototype" className="inline-flex items-center gap-2 rounded-full border border-red-100 bg-red-50 px-3 py-1 text-xs font-semibold text-[#C8102E]">
            <span className="text-[10px]" aria-hidden="true">◆</span>
            Prototype · Not an official ZRA or Zamtel product
          </p>
          <h1 className="mt-5 max-w-xl text-[2.6rem] font-extrabold leading-[1.02] tracking-tight text-neutral-950 sm:text-6xl lg:text-7xl">
            AI Bookkeeping
            <br />
            on Any <span className="text-[#C8102E]">Phone</span>.
          </h1>
          <p className="mt-5 text-lg font-semibold text-neutral-900 sm:text-xl">
            Speak <span className="text-[#C8102E]">•</span> Track <span className="text-[#C8102E]">•</span> Grow
          </p>
          <p className="mt-4 max-w-xl text-sm leading-7 text-neutral-600 sm:text-base">
            KwachaBook turns a market trader’s day — tomatoes at Soweto, braids in Kamwala, a tailor’s repairs, a youth side-business — into a ledger, a sample tax estimate, and a record a lender can actually read.
          </p>
          <div className="mt-8 flex flex-col gap-3 sm:flex-row sm:flex-wrap sm:items-center">
            <Link href="/demo" className="inline-flex items-center justify-center gap-2 rounded-full bg-[#C8102E] px-5 py-3 text-sm font-semibold text-white kb-lift">
              Launch the Soweto Demo <span aria-hidden="true">→</span>
            </Link>
            <button type="button" onClick={watchHow} className="inline-flex items-center justify-center gap-3 rounded-full px-2 py-2 text-sm font-semibold text-neutral-950">
              <span className="grid h-10 w-10 place-items-center rounded-full bg-neutral-950 text-white">
                <Play size={16} fill="currentColor" />
              </span>
              Watch How It Works
            </button>
          </div>
          <ul className="mt-8 flex flex-col gap-3 text-sm text-neutral-700 sm:flex-row sm:flex-wrap sm:gap-x-6">
            <li className="inline-flex items-center gap-2"><ShieldCheck size={16} className="text-[#C8102E]" /> Secure & Private</li>
            <li className="inline-flex items-center gap-2"><Zap size={16} className="text-[#0F6B12]" /> Fast & Easy</li>
            <li className="inline-flex items-center gap-2"><Smartphone size={16} className="text-neutral-950" /> Works on Any Phone</li>
          </ul>
        </div>
        <div className="relative mx-auto w-full max-w-md pb-4 pt-4 lg:max-w-none lg:py-8">
          <PhoneMock />
          <div className="mt-4 grid gap-3 sm:mt-0 sm:block">
            {FLOATS.map((card) => {
              const Icon = card.icon;
              return (
                <div
                  key={card.title}
                  className={`flex items-center gap-3 rounded-2xl border border-neutral-100 bg-white px-3 py-3 shadow-lg sm:absolute sm:w-44 ${card.className}`}
                >
                  <span className="grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-red-50 text-[#C8102E]">
                    <Icon size={18} />
                  </span>
                  <span>
                    <span className="block text-sm font-bold text-neutral-950">{card.title}</span>
                    <span className="block text-xs text-neutral-500">{card.body}</span>
                  </span>
                </div>
              );
            })}
          </div>
        </div>
      </div>
    </section>
  );
}
