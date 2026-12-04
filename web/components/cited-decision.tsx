"use client";

import type { ReactNode } from "react";
import { RaceChart } from "@/components/race-chart";
import { ReplayPlayer } from "@/components/replay-player";
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from "@/components/ui/collapsible";
import { useByRef } from "@/hooks/use-by-ref";
import { racePositionsSchema, replaySchema, type CitedDecision as Decision } from "@/lib/schemas";

function Toggle({ label, children }: { label: string; children: ReactNode }) {
  return (
    <Collapsible className="mt-1.5">
      <CollapsibleTrigger className="group cursor-pointer text-[0.8125rem] font-medium text-muted-foreground hover:text-foreground">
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
    <li className="border-b border-line-soft py-2 last:border-b-0">
      {d.url ? <a className="font-medium" href={d.url} target="_blank" rel="noreferrer">{d.ref}</a> : d.ref}
      {d.title && <span className="text-muted-foreground"> · {d.title}</span>}
      {replay && <Toggle label="Replay the incident"><ReplayPlayer data={replay} /></Toggle>}
      {chart && <Toggle label="Race positions"><RaceChart data={chart} /></Toggle>}
    </li>
  );
}
