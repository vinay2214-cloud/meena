import Link from "next/link";

import { Button } from "@/components/ui/button";

/** The site's 404 content. Used by app/not-found.tsx and wherever a page must look like a 404. */
export function NotFoundView() {
  return (
    <div className="mx-auto flex w-full max-w-7xl flex-1 flex-col items-start justify-center gap-4 px-4 py-16 sm:px-6">
      <h1 className="text-title font-semibold tracking-tight">I couldn&apos;t find that page</h1>
      <p className="text-muted-foreground">The link may be old, or the page has moved.</p>
      <Button asChild size="lg">
        <Link href="/">Back to practice</Link>
      </Button>
    </div>
  );
}
