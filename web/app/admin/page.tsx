import type { Metadata } from "next";

import { AdminConsole } from "@/components/admin/admin-console";

// No page title of its own: after a wrong token the tab must read like any 404.
export const metadata: Metadata = { robots: { index: false, follow: false } };

// Not linked from the nav. Everything past the token form renders only after a valid response.
export default function AdminPage() {
  return <AdminConsole />;
}
