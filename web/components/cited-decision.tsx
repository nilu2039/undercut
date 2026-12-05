"use client";

import type { ReactNode } from "react";
import { RaceChart } from "@/components/race-chart";
import { ReplayPlayer } from "@/components/replay-player";
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from "@/components/ui/collapsible";
import { useByRef } from "@/hooks/use-by-ref";
import { racePositionsSchema, replaySchema, type CitedDecision as Decision } from "@/lib/schemas";
import { track } from "@/lib/analytics";

/** A small "▸ label" switch that shows its children; `open` sets the starting state. */
export function Toggle({ label, children, open = false }: { label: ReactNode; children: ReactNode; open?: boolean }) {
  return (
    <Collapsible className="mt-2" defaultOpen={open}>
      <CollapsibleTrigger className="group cursor-pointer font-mono text-xs tracking-wide text-muted-foreground uppercase hover:text-foreground">
        <span aria-hidden className="mr-1 inline-block transition-transform group-data-[state=open]:rotate-90">▸</span>
        {label}
      </CollapsibleTrigger>
      <CollapsibleContent>{children}</CollapsibleContent>
    </Collapsible>
  );
}

/** One cited decision with its incident replay and race-position chart, when the API has them. */
export function CitedDecision({ decision: d }: { decision: Decision }) {
  const replay = useByRef("/replay", d.ref, replaySchema).data;
  const chart = useByRef("/race-positions", d.ref, racePositionsSchema).data;
  return (
    <li className="rounded-xl border bg-muted/60 px-4 py-3 text-sm transition hover:border-primary/40">
      <div className="flex flex-wrap items-baseline gap-x-2">
        {d.url ? (
          <a
            className="font-mono text-[0.8rem] font-medium text-foreground no-underline hover:text-primary"
            href={d.url}
            target="_blank"
            rel="noreferrer"
            onClick={() => track("decision_reference_opened", { placement: "cited_decision" })}
          >
            {d.ref} ↗
          </a>
        ) : <span className="font-mono text-[0.8rem]">{d.ref}</span>}
        {d.title && <span className="text-muted-foreground">{d.title}</span>}
      </div>
      <div className="flex flex-wrap gap-x-5">
        {replay && <Toggle label="Replay"><ReplayPlayer data={replay} /></Toggle>}
        {chart && <Toggle label="Race positions"><RaceChart data={chart} /></Toggle>}
      </div>
    </li>
  );
}
