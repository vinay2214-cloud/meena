"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

import { cn } from "@/lib/utils";

type Tab = { href: string; label: string; matches: (path: string) => boolean };

// /text and /report/* belong to the practice flow, so they keep "Practice" active.
const TABS: Tab[] = [
  {
    href: "/",
    label: "Practice",
    matches: (p) => p === "/" || p.startsWith("/text") || p.startsWith("/report"),
  },
  { href: "/memory", label: "Memory", matches: (p) => p.startsWith("/memory") },
  { href: "/about", label: "About", matches: (p) => p.startsWith("/about") },
];

function TabList({ pathname }: { pathname: string | null }) {
  return (
    <ul className="flex items-center gap-1">
      {TABS.map((tab) => {
        const active = pathname !== null && tab.matches(pathname);
        return (
          <li key={tab.href}>
            <Link
              href={tab.href}
              aria-current={active ? "page" : undefined}
              className={cn(
                "relative inline-flex h-9 items-center rounded-lg px-3 text-sm transition-colors duration-150",
                "focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none",
                // Active state uses weight and an underline, not colour alone.
                active
                  ? "font-semibold text-foreground after:absolute after:inset-x-3 after:-bottom-px after:h-0.5 after:rounded-full after:bg-primary"
                  : "text-muted-foreground hover:bg-muted hover:text-foreground",
              )}
            >
              {tab.label}
            </Link>
          </li>
        );
      })}
    </ul>
  );
}

export function NavTabs() {
  return <TabList pathname={usePathname()} />;
}

/** Suspense fallback: same links, no active state, for routes with request-time params. */
export function NavTabsFallback() {
  return <TabList pathname={null} />;
}
