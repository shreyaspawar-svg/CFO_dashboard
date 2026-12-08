"use client";

import { RatioCard } from "@/components/ratio-card";
import type { RatioGroup } from "@/lib/ratio-groups";
import type { GlossaryResponse, RatiosResponse } from "@/lib/api";
import type { Unit } from "@/lib/format";
import { cn } from "@/lib/utils";

// Exactly as many columns as cards (up to 5), so a group never leaves an
// empty half-row -- e.g. a 2-card group in a 4-column grid. Static class
// strings so Tailwind can see them.
function columnsFor(count: number): string {
  if (count <= 2) return "grid-cols-2";
  if (count === 3) return "grid-cols-2 sm:grid-cols-3";
  if (count === 4) return "grid-cols-2 sm:grid-cols-4";
  return "grid-cols-2 sm:grid-cols-3 lg:grid-cols-5";
}

export function RatioCardGroup({
  group,
  ratios,
  glossary,
  comparableFrom,
  unit,
  className,
}: {
  group: RatioGroup;
  ratios: RatiosResponse;
  glossary: GlossaryResponse | undefined;
  comparableFrom: string | null;
  unit: Unit;
  className?: string;
}) {
  return (
    <div className={className}>
      <h4 className="mb-2 text-xs font-medium uppercase tracking-wide text-muted">{group.label}</h4>
      <div className={cn("grid gap-3", columnsFor(group.ratios.length))}>
        {group.ratios.map((def) => (
          <RatioCard
            key={def.key}
            def={def}
            ratio={ratios.ratios[def.key]}
            history={(ratios.history ?? {})[def.key] ?? []}
            comparableFrom={comparableFrom}
            glossary={glossary?.entries[def.key]}
            peerBasis={ratios.peer_basis}
            peerCount={ratios.peer_count}
            unit={unit}
          />
        ))}
      </div>
    </div>
  );
}
