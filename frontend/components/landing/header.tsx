"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Menu, X } from "lucide-react";
import { ThemeToggle } from "@/components/theme-toggle";
import { LOGO_SRC } from "@/lib/logo";

const LINKS = [
  { id: "top", label: "Home" },
  { id: "features", label: "Features" },
  { id: "how", label: "How It Works" },
  { id: "about", label: "About" },
  { id: "contact", label: "Contact" },
];

function scrollToId(id: string) {
  const node = document.getElementById(id);
  if (!node) return;
  const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  node.scrollIntoView({ behavior: reduce ? "auto" : "smooth", block: "start" });
}

export function LandingHeader() {
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState("top");

  useEffect(() => {
    const nodes = LINKS.map((link) => document.getElementById(link.id)).filter((node): node is HTMLElement => Boolean(node));
    const observer = new IntersectionObserver(
      (entries) => {
        const visible = entries
          .filter((entry) => entry.isIntersecting)
          .sort((a, b) => b.intersectionRatio - a.intersectionRatio)[0];
        if (visible?.target.id) setActive(visible.target.id);
      },
      { rootMargin: "-30% 0px -55% 0px", threshold: [0.15, 0.4, 0.7] },
    );
    nodes.forEach((node) => observer.observe(node));
    return () => observer.disconnect();
  }, []);

  function go(id: string) {
    setOpen(false);
    setActive(id);
    scrollToId(id);
  }

  return (
    <header className="sticky top-0 z-40 border-b border-neutral-200/80 bg-white/90 backdrop-blur">
      <div className="mx-auto flex h-16 max-w-6xl items-center justify-between gap-3 px-4">
        <a href="#top" onClick={(event) => { event.preventDefault(); go("top"); }} className="flex min-w-0 items-center gap-2">
          <img src={LOGO_SRC.light} alt="KwachaBook — Speak • Track • Grow" className="h-9 w-auto" />
          <span className="hidden truncate text-lg font-extrabold tracking-tight text-neutral-950 sm:inline">
            Kwacha<span className="text-[#C8102E]">Book</span>
          </span>
        </a>
        <nav className="hidden items-center gap-5 lg:flex" aria-label="Page">
          {LINKS.map((link) => (
            <a
              key={link.id}
              href={`#${link.id}`}
              onClick={(event) => {
                event.preventDefault();
                go(link.id);
              }}
              className={
                active === link.id
                  ? "border-b-2 border-[#C8102E] pb-0.5 text-sm font-semibold text-neutral-950"
                  : "border-b-2 border-transparent pb-0.5 text-sm font-medium text-neutral-700 hover:text-neutral-950"
              }
            >
              {link.label}
            </a>
          ))}
        </nav>
        <div className="flex items-center gap-2">
          <ThemeToggle className="!hidden !border-neutral-300 !px-3 !text-neutral-900 lg:!inline-flex" />
          <Link href="/login" className="hidden rounded-full border border-neutral-300 px-4 py-2 text-sm font-semibold text-neutral-900 hover:border-neutral-950 sm:inline-flex">
            Sign In
          </Link>
          <Link href="/demo" className="inline-flex items-center gap-1 rounded-full bg-[#C8102E] px-4 py-2 text-sm font-semibold text-white kb-lift">
            Try Demo <span aria-hidden="true">→</span>
          </Link>
          <button
            type="button"
            className="inline-flex h-10 w-10 items-center justify-center rounded-full border border-neutral-300 text-neutral-950 lg:hidden"
            aria-expanded={open}
            aria-controls="landing-menu"
            aria-label={open ? "Close menu" : "Open menu"}
            onClick={() => setOpen((value) => !value)}
          >
            {open ? <X size={18} /> : <Menu size={18} />}
          </button>
        </div>
      </div>
      <div id="landing-menu" className={open ? "kb-menu is-open lg:hidden" : "kb-menu lg:hidden"} inert={open ? undefined : true}>
        <nav className="flex min-h-0 flex-col gap-1 overflow-hidden border-t border-neutral-200 bg-white px-4 py-3" aria-label="Page">
          {LINKS.map((link) => (
            <a
              key={link.id}
              href={`#${link.id}`}
              onClick={(event) => {
                event.preventDefault();
                go(link.id);
              }}
              className={active === link.id ? "rounded-xl bg-red-50 px-3 py-3 text-sm font-semibold text-[#C8102E]" : "rounded-xl px-3 py-3 text-sm font-medium text-neutral-800"}
            >
              {link.label}
            </a>
          ))}
          <Link href="/login" className="rounded-xl px-3 py-3 text-sm font-semibold text-neutral-900" onClick={() => setOpen(false)}>
            Sign In
          </Link>
          <div className="px-3 py-2">
            <ThemeToggle testId={null} className="!border-neutral-300 !text-neutral-900" />
          </div>
        </nav>
      </div>
    </header>
  );
}
