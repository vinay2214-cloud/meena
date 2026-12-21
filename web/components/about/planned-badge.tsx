import { Badge } from "@/components/ui/badge";
import { FEATURES_LIVE } from "@/lib/launch";

/** "Planned" marker for About copy that describes something not built yet. Hidden once FEATURES_LIVE. */
export function Planned({ when = true }: { when?: boolean }) {
  if (FEATURES_LIVE || !when) return null;
  return (
    <Badge variant="outline" className="ml-2 h-5 align-middle text-muted-foreground">
      Planned
    </Badge>
  );
}
