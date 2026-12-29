import type { Metadata } from "next";
import { Suspense } from "react";

import { ReportView } from "@/components/report/report-view";

export const metadata: Metadata = {
  title: "Report",
  description: "What happened in your practice call with Meena, described, not graded.",
  robots: { index: false, follow: false },
};

async function ReportForCall({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <ReportView id={id} />;
}

// The call id is only known at request time; the report itself loads in the browser.
export default function ReportPage({ params }: PageProps<"/report/[id]">) {
  return (
    <Suspense fallback={<div className="flex-1" />}>
      <ReportForCall params={params} />
    </Suspense>
  );
}
