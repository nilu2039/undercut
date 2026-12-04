"use client";

import { Toggle } from "@/components/cited-decision";
import { ReplayPlayer } from "@/components/replay-player";
import { Badge } from "@/components/ui/badge";
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from "@/components/ui/collapsible";
import { useByRef } from "@/hooks/use-by-ref";
import { pullRefs, toBlocks, toItem, type Block } from "@/lib/blocks";
import { splitCitations, type Piece } from "@/lib/cite";
import { replaySchema, type CitedDecision } from "@/lib/schemas";

type Decisions = Map<string, CitedDecision>;

const chip = "rounded-md px-1.5 py-0 font-mono text-[0.72rem] font-medium";
const decisionChip = `${chip} bg-link-tint text-[var(--accent)] no-underline hover:bg-primary hover:text-white`;
export const articleChip = `${chip} bg-accent text-muted-foreground`;
const INLINE_REFS = 3; // a paragraph with more citations than this folds them into "N sources"
const COMPACT = 4; // a list longer than this shows one row per case, like a timing table
const SINGLE = 2; // a list line citing more decisions than this is a total, not one incident

/** "2026/Canadian Grand Prix/98" -> "Canadian GP · 98"; the full ref stays in the tooltip. */
function short(ref: string): string {
  const [, event, n] = ref.split("/");
  return event && n ? `${event.replace(" Grand Prix", " GP")} · ${n}` : ref;
}

function Ref({ refId, decisions }: { refId: string; decisions: Decisions }) {
  const d = decisions.get(refId);
  if (d?.url) {
    return (
      <Badge asChild className={decisionChip}>
        <a href={d.url} target="_blank" rel="noreferrer" title={`${refId}${d.title ? ` · ${d.title}` : ""}`}>{short(refId)} ↗</a>
      </Badge>
    );
  }
  return <Badge className={refId.includes("/") ? decisionChip : articleChip} title={refId}>{short(refId)}</Badge>;
}

function Refs({ refs, decisions }: { refs: string[]; decisions: Decisions }) {
  return (
    <div className="mt-2.5 flex flex-wrap gap-1.5">
      {refs.map((r) => <Ref key={r} refId={r} decisions={decisions} />)}
    </div>
  );
}

function Pieces({ pieces, decisions, plainRefs = false }: {
  pieces: Piece[];
  decisions: Decisions;
  plainRefs?: boolean; // an article read as part of the sentence ("under B1.8.5"), not a chip
}) {
  return pieces.map((p, i) => {
    if ("ref" in p && plainRefs) return <span key={i} className="font-mono text-[0.88em] text-foreground">{p.ref}</span>;
    if ("ref" in p) return <span key={i} className="mx-0.5 inline-block align-[0.1em]"><Ref refId={p.ref} decisions={decisions} /></span>;
    return p.bold ? <strong key={i} className="font-semibold text-foreground">{p.text}</strong> : p.text;
  });
}

/** A paragraph; a long run of citations folds into "▸ N sources" so the sentence stays readable. */
function Paragraph({ text, lead, decisions }: { text: string; lead: boolean; decisions: Decisions }) {
  const pulled = pullRefs(text);
  const fold = pulled.refs.length > INLINE_REFS;
  return (
    <div className={lead ? "text-xl leading-relaxed font-medium text-foreground" : "mt-4 leading-[1.75] text-foreground/85"}>
      <p>
        <Pieces pieces={fold ? pulled.body : splitCitations(text)} decisions={decisions} plainRefs={fold} />
      </p>
      {fold && (
        <div className="text-base font-normal">
          <Toggle label={`${pulled.refs.length} sources`}><Refs refs={pulled.refs} decisions={decisions} /></Toggle>
        </div>
      )}
    </div>
  );
}

const replayButton =
  "cursor-pointer rounded-md border border-primary/40 px-1.5 font-mono text-[0.72rem] text-primary hover:bg-primary hover:text-white data-[state=open]:bg-primary data-[state=open]:text-white";

/** One decision behind a total: its document, its title and its own replay. Mounted only when the total is
 * opened, so the replays are fetched then. */
function DecisionRow({ refId, decisions }: { refId: string; decisions: Decisions }) {
  const replay = useByRef("/replay", refId, replaySchema).data;
  return (
    <Collapsible asChild>
      <li className="border-b border-line-soft py-2 text-sm last:border-b-0">
        <div className="flex flex-wrap items-center gap-2">
          <Ref refId={refId} decisions={decisions} />
          <span className="min-w-0 flex-1 text-muted-foreground">{decisions.get(refId)?.title}</span>
          {replay && <CollapsibleTrigger className={replayButton}>▶ Replay</CollapsibleTrigger>}
        </div>
        {replay && <CollapsibleContent><ReplayPlayer data={replay} /></CollapsibleContent>}
      </li>
    </Collapsible>
  );
}

/** One case: session tag, who and where, what happened, its sources, and its replay when there is one.
 * `compact`: one dense row for long lists, with the replay behind a small button. */
function CaseCard({ text, number, compact, decisions }: {
  text: string;
  number: number | null;
  compact: boolean;
  decisions: Decisions;
}) {
  const item = toItem(text);
  const cited = item.refs.filter((r) => r.includes("/"));
  // a line backed by many decisions is a total ("19 penalised collisions"), not one incident: its decisions
  // fold away and it gets no replay, which would only show the first of them
  const summary = cited.length > SINGLE;
  const replay = useByRef("/replay", summary ? undefined : cited[0], replaySchema).data;
  const tag = (item.tag || number !== null) && (
    <span className="font-mono text-[0.7rem] tracking-widest text-flag uppercase">
      {number !== null && `${String(number).padStart(2, "0")} `}{item.tag}
    </span>
  );
  const watch = replay && (
    <Toggle label={<span className="text-primary">▶ Replay the incident</span>}><ReplayPlayer data={replay} /></Toggle>
  );
  if (summary) {
    return (
      <li className={compact ? "border-b border-line-soft py-2.5 last:border-b-0" : "rounded-xl border bg-muted/50 px-5 py-3.5"}>
        <p className="leading-snug">
          {tag && <>{tag} </>}
          {item.subject && <span className="mr-1.5 font-semibold text-foreground">{item.subject}</span>}
          <span className="text-foreground/80"><Pieces pieces={item.body} decisions={decisions} plainRefs /></span>
        </p>
        <Toggle label={`${cited.length} decisions`}>
          <ul className="mt-2 rounded-lg border bg-background/40 px-3 py-1">
            {cited.map((r) => <DecisionRow key={r} refId={r} decisions={decisions} />)}
          </ul>
        </Toggle>
      </li>
    );
  }
  if (compact) {
    // one line: who, what, then the decision and a replay switch on the right; articles stay in "All sources"
    return (
      <Collapsible asChild>
        <li className="border-b border-line-soft py-2.5 last:border-b-0">
          <div className="grid items-baseline gap-x-3 gap-y-1.5 sm:grid-cols-[1fr_auto]">
            <p className="leading-snug">
              {tag && <>{tag} </>}
              {item.subject && <span className="mr-1.5 font-semibold text-foreground">{item.subject}</span>}
              <span className="text-foreground/80"><Pieces pieces={item.body} decisions={decisions} plainRefs /></span>
            </p>
            <span className="flex flex-wrap items-center gap-1.5 sm:justify-end">
              {cited.map((r) => <Ref key={r} refId={r} decisions={decisions} />)}
              {replay && (
                <CollapsibleTrigger className={replayButton}>▶ Replay</CollapsibleTrigger>
              )}
            </span>
          </div>
          {replay && <CollapsibleContent><ReplayPlayer data={replay} /></CollapsibleContent>}
        </li>
      </Collapsible>
    );
  }
  return (
    <li className="relative rounded-xl border bg-muted/50 py-3.5 pr-4 pl-5">
      <span className="absolute top-3.5 bottom-3.5 left-0 w-[3px] rounded-r bg-primary/70" aria-hidden />
      {tag && <p className="mb-1">{tag}</p>}
      {item.subject && <p className="font-semibold text-foreground">{item.subject}</p>}
      <p className="leading-relaxed text-foreground/80"><Pieces pieces={item.body} decisions={decisions} plainRefs /></p>
      {item.refs.length > 0 && <Refs refs={item.refs} decisions={decisions} />}
      {watch}
    </li>
  );
}

function List({ block, decisions }: { block: Extract<Block, { kind: "list" }>; decisions: Decisions }) {
  const compact = block.items.length > COMPACT;
  return (
    <ol className={compact ? "mt-3 rounded-xl border bg-muted/40 px-4 py-1" : "mt-4 grid gap-2.5"}>
      {block.items.map((text, j) => (
        <CaseCard
          key={j}
          text={text}
          number={block.start === null ? null : block.start + j}
          compact={compact}
          decisions={decisions}
        />
      ))}
    </ol>
  );
}

/** The answer laid out for reading: the first paragraph as the verdict, "Heading:" lines as section labels,
 * and every list line as a case card. */
export function AnswerText({ answer, decisions }: { answer: string; decisions: Decisions }) {
  return toBlocks(answer).map((b, i) => {
    if (b.kind === "h") {
      return <h3 key={i} className="mt-8 mb-3 font-mono text-xs tracking-widest text-muted-foreground uppercase">{b.text}</h3>;
    }
    if (b.kind === "p") return <Paragraph key={i} text={b.text} lead={i === 0} decisions={decisions} />;
    return <List key={i} block={b} decisions={decisions} />;
  });
}
