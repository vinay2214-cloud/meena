"use client";

import Link from "next/link";
import { useEffect } from "react";

import { Button } from "@/components/ui/button";

// Never show raw errors (R10). Log for developers, show a plain next step.
export default function ErrorPage({ error, retry }: { error: unknown; retry: () => void }) {
  useEffect(() => {
    console.error(error);
  }, [error]);

  return (
    <div className="mx-auto flex w-full max-w-7xl flex-1 flex-col items-start justify-center gap-4 px-4 py-16 sm:px-6">
      <h1 className="text-title font-semibold tracking-tight">Something went wrong on this page</h1>
      <p className="text-muted-foreground">I couldn&apos;t load it. Try again, or go back to practice.</p>
      <div className="flex flex-wrap gap-2">
        <Button size="lg" onClick={() => retry()}>
          Try again
        </Button>
        <Button asChild size="lg" variant="outline">
          <Link href="/">Back to practice</Link>
        </Button>
      </div>
    </div>
  );
}
