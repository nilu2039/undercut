"use client";

import { useEffect, useState, type FormEvent } from "react";
import { splitCitations } from "@/lib/cite";
import { RaceChart, type RacePositions } from "./RaceChart";
import { ReplayPlayer, type Replay } from "./ReplayPlayer";

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

type CitedDecision = { ref: string; title: string | null; url: string | null };
type AskResponse = {
  question: string;
  answer: string;
  cited_decisions: CitedDecision[];
  cited_articles: string[];
  cached: boolean;
};

const EXAMPLES = [
  "What penalties were given for driving unnecessarily slowly in 2026?",
  "Were track limits penalties consistent this season?",
  "What did Hadjar get in Las Vegas, and under which article?",
];

/** The API's error text for 429/503/422, else a generic message (500s are plain text). */
async function errorMessage(res: Response): Promise<string> {
  if (res.status === 429 || res.status === 503) {
    const body = (await res.json().catch(() => null)) as { detail?: unknown } | null;
    if (typeof body?.detail === "string") return `${body.detail[0].toUpperCase()}${body.detail.slice(1)}.`;
  }
  if (res.status === 422) return "Questions must be 3 to 500 characters.";
  return "Something went wrong. Please try again later.";
}

/** `GET path?ref=` for each cited decision, keyed by ref; decisions without one (404) are left out. */
function useByRef<T extends { ref: string }>(path: string, refs: string[]): Map<string, T> {
  const [found, setFound] = useState(new Map<string, T>());
  const key = refs.join("\n");
  useEffect(() => {
    let live = true;
    void Promise.all(
      key.split("\n").map((ref) =>
        fetch(`${API_URL}${path}?ref=${encodeURIComponent(ref)}`)
          .then((r) => (r.ok ? (r.json() as Promise<T>) : null))
          .catch(() => null),
      ),
    ).then((items) => {
      if (live) setFound(new Map(items.filter((c) => c !== null).map((c) => [c.ref, c])));
    });
    return () => {
      live = false;
    };
  }, [path, key]);
  return found;
}

function Answer({ data }: { data: AskResponse }) {
  const decisions = new Map(data.cited_decisions.map((d) => [d.ref, d]));
  const refs = data.cited_decisions.map((d) => d.ref);
  const charts = useByRef<RacePositions>("/race-positions", refs);
  const replays = useByRef<Replay>("/replay", refs);
  return (
    <section className="answer" aria-live="polite">
      <div className="answer-text">
        {splitCitations(data.answer).map((p, i) => {
          if ("text" in p) return p.text;
          const url = decisions.get(p.ref)?.url;
          return url ? (
            <a key={i} className="ref" href={url} target="_blank" rel="noreferrer" title={decisions.get(p.ref)?.title ?? undefined}>
              {p.ref}
            </a>
          ) : (
            <span key={i} className="ref">{p.ref}</span>
          );
        })}
      </div>
      {data.cited_decisions.length > 0 && (
        <>
          <h2>Decisions cited</h2>
          <ul className="cited">
            {data.cited_decisions.map((d) => (
              <li key={d.ref}>
                {d.url ? <a href={d.url} target="_blank" rel="noreferrer">{d.ref}</a> : d.ref}
                {d.title && <span className="muted"> · {d.title}</span>}
                {replays.has(d.ref) && (
                  <details className="chart-toggle">
                    <summary>Replay the incident</summary>
                    <ReplayPlayer data={replays.get(d.ref)!} />
                  </details>
                )}
                {charts.has(d.ref) && (
                  <details className="chart-toggle">
                    <summary>Race positions</summary>
                    <RaceChart data={charts.get(d.ref)!} />
                  </details>
                )}
              </li>
            ))}
          </ul>
        </>
      )}
      {data.cited_articles.length > 0 && (
        <>
          <h2>Articles cited</h2>
          <p className="muted">{data.cited_articles.join(", ")}</p>
        </>
      )}
    </section>
  );
}

export default function Home() {
  const [question, setQuestion] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<AskResponse | null>(null);

  async function ask(q: string) {
    setLoading(true);
    setError(null);
    setResult(null);
    try {
      const res = await fetch(`${API_URL}/ask`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question: q }),
      });
      if (res.ok) setResult((await res.json()) as AskResponse);
      else setError(await errorMessage(res));
    } catch {
      setError("Could not reach the server. Please try again later.");
    } finally {
      setLoading(false);
    }
  }

  function onSubmit(e: FormEvent) {
    e.preventDefault();
    if (question.trim().length >= 3) void ask(question.trim());
  }

  return (
    <main>
      <h1>Undercut</h1>
      <p className="lede">
        Ask about an incident and get similar stewards&apos; decisions from the 2026 season, the penalties
        given and whether they were consistent, each cited to its FIA document and regulation article.
      </p>

      <form onSubmit={onSubmit}>
        <label htmlFor="q" className="muted">Your question</label>
        <textarea
          id="q"
          value={question}
          maxLength={500}
          placeholder="e.g. What penalties were given for unsafe releases?"
          onChange={(e) => setQuestion(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) onSubmit(e);
          }}
        />
        <button type="submit" disabled={loading || question.trim().length < 3}>
          {loading ? "Searching decisions…" : "Ask"}
        </button>
      </form>

      <div className="examples">
        {EXAMPLES.map((q) => (
          <button key={q} type="button" disabled={loading} onClick={() => { setQuestion(q); void ask(q); }}>
            {q}
          </button>
        ))}
      </div>

      {loading && <p className="muted" role="status">Reading the decisions. This takes about 10 seconds.</p>}
      {error && <p className="error" role="alert">{error}</p>}
      {result && <Answer data={result} />}

      <footer>
        Answers are generated by a language model and may contain mistakes; check the linked FIA documents.
        Penalty and driving standards guidelines guide the stewards and are not regulations. Non-commercial
        project, not affiliated with Formula 1, the FIA or any team. Source documents are published by the
        FIA at fia.com.
      </footer>
    </main>
  );
}
