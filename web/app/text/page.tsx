import type { Metadata } from "next";

import { TextTwinView } from "@/components/text/text-twin-view";

export const metadata: Metadata = {
  title: "Text practice",
  description: "Practise the same conversation with Meena by text. An AI character, practice only.",
};

export default function TextPage() {
  return <TextTwinView />;
}
