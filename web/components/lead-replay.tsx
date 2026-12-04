"use client";

import { useQueries } from "@tanstack/react-query";
import { ReplayPlayer } from "@/components/replay-player";
import { getByRef } from "@/lib/api";
import { replaySchema, type CitedDecision } from "@/lib/schemas";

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
    <div className="mb-6 border-b border-line-soft pb-4">
      <p className="text-sm font-medium text-muted-foreground">
        The incident · {d.url ? <a href={d.url} target="_blank" rel="noreferrer">{d.ref}</a> : d.ref}
        {d.title && <span className="font-normal"> · {d.title}</span>}
      </p>
      <ReplayPlayer data={replay} />
    </div>
  );
}
