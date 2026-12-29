import type { Metadata } from "next";

import { MemoryView } from "@/components/memory/memory-view";

export const metadata: Metadata = {
  title: "Memory",
  description: "What Meena remembers about your practice calls, and how to make her forget.",
};

export default function MemoryPage() {
  return <MemoryView />;
}
