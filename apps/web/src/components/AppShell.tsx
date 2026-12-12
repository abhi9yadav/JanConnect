"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useAppContext } from "@/components/Providers";

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const { lang, setLang, t, followedAreas } = useAppContext();

  const navItems = [
    { href: "/", label: t.navHome },
    { href: "/elections", label: lang === "hi" ? "चुनाव" : "Elections" },
    { href: "/feed", label: t.navFeed },
    { href: "/projects", label: t.navProjects },
    { href: "/notices", label: t.navNotices },
    { href: "/tenders", label: t.navTenders },
    { href: "/schemes", label: t.navSchemes },
    { href: "/community", label: t.navChaupal },
    { href: "/demands", label: t.navDemands },
    { href: "/report", label: t.navReport },
    { href: "/ask-ai", label: t.navAskAI },
    { href: "/notifications", label: t.navNotifications },
    { href: "/explore", label: t.navExplore },
    { href: "/map", label: t.navMap },
    { href: "/search", label: t.navSearch },
    { href: "/profile", label: t.navProfile },
  ];

  return (
    <div className="flex min-h-screen flex-col bg-slate-50 text-slate-900">
      <div className="bg-[#0f2942] px-4 py-1.5 text-center text-xs text-slate-100">
        {t.disclaimerShort}
      </div>

      <header className="sticky top-0 z-30 border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-6xl items-center justify-between gap-3 px-4 py-3">
          <Link href="/" className="flex items-center gap-2.5">
            <span className="inline-flex h-9 w-9 items-center justify-center rounded-lg bg-emerald-700 text-base font-bold text-white">
              JC
            </span>
            <div>
              <div className="text-base font-bold leading-tight text-[#0f2942]">{t.brand}</div>
              <div className="hidden text-xs text-slate-500 sm:block">{t.tagline}</div>
            </div>
          </Link>

          <div className="flex items-center gap-2">
            <Link
              href="/onboarding"
              className="rounded-lg border border-emerald-700 px-3 py-2 text-xs font-semibold text-emerald-800 hover:bg-emerald-50"
            >
              {t.navOnboarding} ({followedAreas.length})
            </Link>
            <button
              onClick={() => setLang(lang === "hi" ? "en" : "hi")}
              className="rounded-lg bg-[#0f2942] px-3 py-2 text-xs font-semibold text-white hover:bg-[#173b5e]"
              aria-label="Switch language"
            >
              {t.langSwitch}
            </button>
          </div>
        </div>

        <nav className="mx-auto flex max-w-6xl gap-1 overflow-x-auto px-4 pb-2">
          {navItems.map((item) => {
            const active =
              item.href === "/" ? pathname === "/" : pathname.startsWith(item.href);
            return (
              <Link
                key={item.href}
                href={item.href}
                className={`shrink-0 rounded-md px-3 py-2 text-sm font-medium ${
                  active
                    ? "bg-emerald-700 text-white"
                    : "text-slate-700 hover:bg-slate-100"
                }`}
              >
                {item.label}
              </Link>
            );
          })}
        </nav>
      </header>

      <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-5">{children}</main>

      <footer className="border-t border-slate-200 bg-white px-4 py-6 text-xs text-slate-600">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4">
          <div>
            <strong>{t.brand}</strong> — {t.disclaimerShort}
          </div>
          <div className="flex gap-4">
            <Link href="/about" className="underline hover:text-slate-900">
              {t.about}
            </Link>
            <Link href="/privacy" className="underline hover:text-slate-900">
              {t.privacy}
            </Link>
            <Link href="/terms" className="underline hover:text-slate-900">
              {t.terms}
            </Link>
          </div>
        </div>
      </footer>
    </div>
  );
}
