import Link from "next/link";
import { Suspense } from "react";

import { Badge } from "@/components/ui/badge";

import { NavTabs, NavTabsFallback } from "./nav-tabs";
import { ThemeToggle } from "./theme-toggle";

export function SiteHeader() {
  return (
    <header className="sticky top-0 z-40 border-b bg-background/90 backdrop-blur supports-[backdrop-filter]:bg-background/75">
      <div className="mx-auto flex w-full max-w-7xl flex-wrap items-center gap-x-4 gap-y-1 px-4 py-2 sm:flex-nowrap sm:px-6">
        <Link
          href="/"
          className="rounded-lg text-lg font-semibold tracking-tight focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none"
        >
          Meena
        </Link>

        {/* Below 640 px the tabs move to their own row. */}
        <nav aria-label="Main" className="order-last w-full sm:order-none sm:w-auto">
          <Suspense fallback={<NavTabsFallback />}>
            <NavTabs />
          </Suspense>
        </nav>

        <div className="ml-auto flex items-center gap-2">
          <Badge
            variant="outline"
            className="h-6 border-highlight/60 bg-highlight/10 px-2.5 text-foreground"
          >
            AI character · practice only
          </Badge>
          <ThemeToggle />
        </div>
      </div>
    </header>
  );
}
