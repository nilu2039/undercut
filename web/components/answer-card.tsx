import { CitedDecision } from "@/components/cited-decision";
import { LeadReplay } from "@/components/lead-replay";
import { ShareBar } from "@/components/share-bar";
import { Badge } from "@/components/ui/badge";
import { splitCitations } from "@/lib/cite";
import type { AskResponse } from "@/lib/schemas";

const chip = "mx-0.5 rounded-md px-1.5 py-0 align-[0.12em] font-mono text-[0.72rem] font-medium";
const decisionChip = `${chip} bg-link-tint text-[var(--accent)] no-underline hover:bg-primary hover:text-white`;
const articleChip = `${chip} bg-accent text-muted-foreground`;
const label = "font-mono text-xs tracking-widest uppercase";

/** "2026/Canadian Grand Prix/98" -> "Canadian GP · 98"; the full ref stays in the tooltip. */
function short(ref: string): string {
  const [, event, n] = ref.split("/");
  return event && n ? `${event.replace(" Grand Prix", " GP")} · ${n}` : ref;
}

export function AnswerCard({ data }: { data: AskResponse }) {
  const decisions = new Map(data.cited_decisions.map((d) => [d.ref, d]));
  return (
    <section className="rise mt-10 overflow-hidden rounded-2xl border bg-card shadow-[0_30px_80px_-30px_rgb(0_0_0/0.9)]" aria-live="polite">
      <div className="kerb" aria-hidden />
      <div className="flex items-center justify-between border-b px-6 py-3">
        <span className={`${label} flex items-center gap-2 text-flag`}>
          <span className="h-3 w-1 bg-flag" aria-hidden />
          Stewards&apos; verdict
        </span>
        <span className={`${label} text-faint`}>
          {data.cited_decisions.length} decisions · {data.cited_articles.length} articles
        </span>
      </div>
      <div className="p-6">
        <LeadReplay decisions={data.cited_decisions} />
        <div className="text-[1.0625rem] leading-[1.8] whitespace-pre-wrap text-foreground/90 [&_strong]:text-foreground">
          {splitCitations(data.answer).map((p, i) => {
            if ("text" in p) return p.bold ? <strong key={i} className="font-semibold">{p.text}</strong> : p.text;
            const d = decisions.get(p.ref);
            if (d?.url) {
              return (
                <Badge key={i} asChild className={decisionChip}>
                  <a href={d.url} target="_blank" rel="noreferrer" title={`${p.ref}${d.title ? ` · ${d.title}` : ""}`}>{short(p.ref)}</a>
                </Badge>
              );
            }
            return <Badge key={i} className={p.ref.includes("/") ? decisionChip : articleChip} title={p.ref}>{short(p.ref)}</Badge>;
          })}
        </div>
        {data.cited_decisions.length > 0 && (
          <>
            <h2 className={`${label} mt-8 mb-3 text-muted-foreground`}>Decisions cited</h2>
            <ul className="grid gap-2">
              {data.cited_decisions.map((d) => <CitedDecision key={d.ref} decision={d} />)}
            </ul>
          </>
        )}
        {data.cited_articles.length > 0 && (
          <>
            <h2 className={`${label} mt-8 mb-3 text-muted-foreground`}>Articles cited</h2>
            <div className="flex flex-wrap gap-1.5">
              {data.cited_articles.map((a) => <Badge key={a} className={articleChip}>{a}</Badge>)}
            </div>
          </>
        )}
        <ShareBar question={data.question} />
      </div>
    </section>
  );
}
