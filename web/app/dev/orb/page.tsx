import type { Metadata } from "next";

import { OrbPlayground } from "./orb-playground";

// Developer demo route (T3). Not linked from the site navigation.
export const metadata: Metadata = {
  title: "Orb states (dev)",
  robots: { index: false, follow: false },
};

export default function OrbDevPage() {
  return (
    <div className="mx-auto w-full max-w-7xl px-4 py-10 sm:px-6">
      <h1 className="text-title font-semibold tracking-tight">Orb states</h1>
      <p className="mt-2 max-w-2xl text-muted-foreground">
        CSS fallback orb in every call state. Turn on reduced motion in your system settings to
        see the static version.
      </p>
      <OrbPlayground />
    </div>
  );
}
