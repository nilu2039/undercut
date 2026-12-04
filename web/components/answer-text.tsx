import { Badge } from "@/components/ui/badge";
import { toBlocks, toItem } from "@/lib/blocks";
import { splitCitations, type Piece } from "@/lib/cite";
import type { CitedDecision } from "@/lib/schemas";

const chip = "rounded-md px-1.5 py-0 font-mono text-[0.72rem] font-medium";
const decisionChip = `${chip} bg-link-tint text-[var(--accent)] no-underline hover:bg-primary hover:text-white`;
export const articleChip = `${chip} bg-accent text-muted-foreground`;

/** "2026/Canadian Grand Prix/98" -> "Canadian GP · 98"; the full ref stays in the tooltip. */
function short(ref: string): string {
  const [, event, n] = ref.split("/");
  return event && n ? `${event.replace(" Grand Prix", " GP")} · ${n}` : ref;
}

function Ref({ refId, decisions }: { refId: string; decisions: Map<string, CitedDecision> }) {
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

function Pieces({ pieces, decisions, plainRefs = false }: {
  pieces: Piece[];
  decisions: Map<string, CitedDecision>;
  plainRefs?: boolean; // an article read as part of the sentence ("under B1.8.5"), not a chip
}) {
  return pieces.map((p, i) => {
    if ("ref" in p && plainRefs) return <span key={i} className="font-mono text-[0.88em] text-foreground">{p.ref}</span>;
    if ("ref" in p) return <span key={i} className="mx-0.5 inline-block align-[0.1em]"><Ref refId={p.ref} decisions={decisions} /></span>;
    return p.bold ? <strong key={i} className="font-semibold text-foreground">{p.text}</strong> : p.text;
  });
}

/** The answer laid out for reading: the first sentence as the verdict, "Heading:" lines as section labels,
 * and every list line as a card (session tag, who and where, what happened, its sources underneath). */
export function AnswerText({ answer, decisions }: { answer: string; decisions: Map<string, CitedDecision> }) {
  return toBlocks(answer).map((b, i) => {
    if (b.kind === "h") {
      return <h3 key={i} className="mt-8 mb-3 font-mono text-xs tracking-widest text-muted-foreground uppercase">{b.text}</h3>;
    }
    if (b.kind === "p") {
      return (
        <p key={i} className={i === 0 ? "text-xl leading-relaxed font-medium text-foreground" : "mt-4 leading-[1.75] text-foreground/85"}>
          <Pieces pieces={splitCitations(b.text)} decisions={decisions} />
        </p>
      );
    }
    return (
      <ol key={i} className="mt-4 grid gap-2.5">
        {b.items.map((text, j) => {
          const item = toItem(text);
          return (
            <li key={j} className="relative rounded-xl border bg-muted/50 py-3.5 pr-4 pl-5">
              <span className="absolute top-3.5 bottom-3.5 left-0 w-[3px] rounded-r bg-primary/70" aria-hidden />
              {(item.tag || b.start !== null) && (
                <p className="mb-1 font-mono text-[0.7rem] tracking-widest text-flag uppercase">
                  {b.start !== null && `${String(b.start + j).padStart(2, "0")} `}{item.tag}
                </p>
              )}
              {item.subject && <p className="font-semibold text-foreground">{item.subject}</p>}
              <p className="leading-relaxed text-foreground/80"><Pieces pieces={item.body} decisions={decisions} plainRefs /></p>
              {item.refs.length > 0 && (
                <div className="mt-2.5 flex flex-wrap gap-1.5">
                  {item.refs.map((r) => <Ref key={r} refId={r} decisions={decisions} />)}
                </div>
              )}
            </li>
          );
        })}
      </ol>
    );
  });
}
