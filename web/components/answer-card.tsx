import { CitedDecision } from "@/components/cited-decision";
import { LeadReplay } from "@/components/lead-replay";
import { ShareBar } from "@/components/share-bar";
import { Badge } from "@/components/ui/badge";
import { splitCitations } from "@/lib/cite";
import type { AskResponse } from "@/lib/schemas";

const chip = "mx-0.5 bg-accent align-[0.1em] font-sans text-muted-foreground";
const heading = "mt-6 mb-2 border-t border-line-soft pt-5 text-sm font-medium text-muted-foreground";

export function AnswerCard({ data }: { data: AskResponse }) {
  const decisions = new Map(data.cited_decisions.map((d) => [d.ref, d]));
  return (
    <section className="mt-8 rounded-xl border border-line-soft bg-card p-6 shadow-xs" aria-live="polite">
      <LeadReplay decisions={data.cited_decisions} />
      <div className="font-serif text-lg/relaxed whitespace-pre-wrap">
        {splitCitations(data.answer).map((p, i) => {
          if ("text" in p) return p.bold ? <strong key={i} className="font-semibold">{p.text}</strong> : p.text;
          const d = decisions.get(p.ref);
          return d?.url ? (
            <Badge key={i} asChild className={`${chip} no-underline hover:bg-link-tint hover:text-link`}>
              <a href={d.url} target="_blank" rel="noreferrer" title={d.title ?? undefined}>{p.ref}</a>
            </Badge>
          ) : (
            <Badge key={i} className={chip}>{p.ref}</Badge>
          );
        })}
      </div>
      {data.cited_decisions.length > 0 && (
        <>
          <h2 className={heading}>Decisions cited</h2>
          <ul className="text-sm">
            {data.cited_decisions.map((d) => <CitedDecision key={d.ref} decision={d} />)}
          </ul>
        </>
      )}
      {data.cited_articles.length > 0 && (
        <>
          <h2 className={heading}>Articles cited</h2>
          <p className="text-sm text-muted-foreground">{data.cited_articles.join(", ")}</p>
        </>
      )}
      <ShareBar question={data.question} />
    </section>
  );
}
