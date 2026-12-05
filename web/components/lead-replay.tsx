"use client";

import { useQueries } from "@tanstack/react-query";
import { ReplayPlayer } from "@/components/replay-player";
import { getByRef } from "@/lib/api";
import { replaySchema, type CitedDecision } from "@/lib/schemas";
import { track } from "@/lib/analytics";

/** The first cited decision that has an incident replay, shown open above the answer.
 * Same query keys as `useByRef("/replay", ...)`, so the decision list below reuses these fetches. */
export function LeadReplay({ decisions }: { decisions: CitedDecision[] }) {
  const results = useQueries({
    queries: decisions.map((d) => ({
      queryKey: ["/replay", d.ref],
      queryFn: () => getByRef("/replay", d.ref, replaySchema),
      staleTime: Infinity,
      retry: 1,
    })),
  });
  // wait for earlier decisions to settle so the shown replay doesn't swap once they arrive
  const i = results.findIndex((r) => r.isPending || r.data);
  const replay = results[i]?.data;
  if (!replay) return null;
  const d = decisions[i];
  return (
    <div className="mb-8 rounded-xl border bg-background/60 p-4">
      <p className="flex flex-wrap items-baseline gap-x-2 text-sm">
        <span className="font-mono text-xs tracking-widest text-primary uppercase">● The incident</span>
        {d.url ? (
          <a
            className="font-mono text-xs text-muted-foreground"
            href={d.url}
            target="_blank"
            rel="noreferrer"
            onClick={() => track("decision_reference_opened", { placement: "lead_replay" })}
          >
            {d.ref}
          </a>
        ) : d.ref}
        {d.title && <span className="text-muted-foreground">{d.title}</span>}
      </p>
      <ReplayPlayer data={replay} />
    </div>
  );
}
