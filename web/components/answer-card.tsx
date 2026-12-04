import { AnswerText, articleChip } from "@/components/answer-text";
import { CitedDecision } from "@/components/cited-decision";
import { LeadReplay } from "@/components/lead-replay";
import { ShareBar } from "@/components/share-bar";
import { Badge } from "@/components/ui/badge";
import type { AskResponse } from "@/lib/schemas";

const label = "font-mono text-xs tracking-widest uppercase";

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
        <AnswerText answer={data.answer} decisions={decisions} />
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
