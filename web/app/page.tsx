import type { Metadata } from "next";
import { Suspense } from "react";
import { AskPanel } from "@/components/ask-panel";
import { LogoMark } from "@/components/logo-mark";

/** `?q=` from a shared link; the first one if repeated. */
async function sharedQuestion(searchParams: PageProps<"/">["searchParams"]): Promise<string | undefined> {
  const q = (await searchParams).q;
  return (Array.isArray(q) ? q[0] : q)?.slice(0, 500);
}

export async function generateMetadata({ searchParams }: PageProps<"/">): Promise<Metadata> {
  const q = await sharedQuestion(searchParams);
  if (!q) return {};
  const image = `/og?q=${encodeURIComponent(q)}`;
  return {
    title: `${q} · Undercut`,
    openGraph: { title: q, images: [image] },
    twitter: { card: "summary_large_image", title: q, images: [image] },
  };
}

/** Reads `?q=` at request time; the heading and footer around it stay prerendered. */
async function SharedAsk({ searchParams }: { searchParams: PageProps<"/">["searchParams"] }) {
  return <AskPanel initialQuestion={await sharedQuestion(searchParams)} intro={intro} home={home} />;
}

/** Hero; beside an answer on wide screens it shrinks and drops its explainer to leave room for the ask box. */
const intro = (
  <>
    <h1 className="mt-16 font-display text-[clamp(3.5rem,13vw,7rem)] leading-[0.85] font-extrabold uppercase italic lg:group-data-split:mt-8 lg:group-data-split:text-6xl">
      Was that a <span className="text-primary">penalty?</span>
    </h1>
    <p className="mt-6 max-w-[34rem] text-lg text-muted-foreground lg:group-data-split:hidden">
      Ask about any incident. Get the stewards&apos; precedents, the penalties handed out and whether they were
      consistent, each cited to its FIA document and regulation article.
    </p>
  </>
);

const FEATURES = [
  {
    label: "Precedents",
    title: "Incidents like yours",
    text: "Every 2026 stewards' decision, searched by what happened: the collisions, track limits and unsafe releases closest to your question.",
  },
  {
    label: "Penalties",
    title: "Was it consistent?",
    text: "What each driver got and under which regulation article, side by side, so you can see whether like was punished like.",
  },
  {
    label: "Replays",
    title: "Watch the incident",
    text: "The cars on the track map from 10 seconds before to 6 after, with speed, gear, throttle and brake. Race decisions add the lap-by-lap positions.",
  },
];

/** The landing under the ask box: what the site does, replays included. Gone once a question is asked. */
const home = (
  <section aria-labelledby="what" className="mt-16">
    <h2 id="what" className="flex items-center gap-2 font-mono text-xs tracking-widest text-flag uppercase">
      <span className="h-3 w-1 bg-flag" aria-hidden />
      What you get
    </h2>
    <ol className="mt-5 grid gap-3 sm:grid-cols-3">
      {FEATURES.map((f, i) => (
        <li key={f.label} className="rounded-xl border bg-card/60 p-4">
          <p className="font-mono text-xs tracking-widest text-faint uppercase">
            {String(i + 1).padStart(2, "0")} · {f.label}
          </p>
          <h3 className="mt-2 font-display text-2xl leading-tight font-bold uppercase italic">{f.title}</h3>
          <p className="mt-2 text-sm text-muted-foreground">{f.text}</p>
        </li>
      ))}
    </ol>
    <p className="mt-6 font-mono text-xs leading-relaxed text-faint">
      Every answer cites its FIA document numbers and regulation articles, linked to the original PDFs.
    </p>
  </section>
);

export default function Home({ searchParams }: PageProps<"/">) {
  return (
    <>
      <div className="kerb" aria-hidden />
      <main className="mx-auto max-w-[760px] px-5 pt-10 pb-12 lg:has-data-split:max-w-[1600px] lg:has-data-split:px-8">
        <header className="flex items-center justify-between font-mono text-xs tracking-widest text-muted-foreground uppercase">
          <span className="flex items-center gap-2.5 font-display text-2xl font-extrabold tracking-normal text-foreground normal-case italic">
            <LogoMark size={28} className="ring-1 ring-border rounded-[7px]" />
            <span>
              Under<span className="text-primary">cut</span>
            </span>
          </span>
          <span className="flex items-center gap-5">
            <span className="flex items-center gap-2">
              <span className="size-2 animate-pulse rounded-full bg-[var(--green)]" aria-hidden />
              2026 season
            </span>
            <a
              href="https://github.com/nilu2039/undercut"
              target="_blank"
              rel="noopener noreferrer"
              aria-label="Source on GitHub"
              className="text-muted-foreground transition-colors hover:text-foreground"
            >
              {/* GitHub mark (Octicons mark-github, MIT) */}
              <svg viewBox="0 0 16 16" className="size-5" fill="currentColor" aria-hidden>
                <path d="M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 0-.19-.01-.82-.01-1.49-2.01.37-2.53-.49-2.69-.94-.09-.23-.48-.94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 1.23.82.72 1.21 1.87.87 2.33.66.07-.52.28-.87.51-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82.64-.18 1.32-.27 2-.27.68 0 1.36.09 2 .27 1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48 0 1.07-.01 1.93-.01 2.2 0 .21.15.46.55.38A8.013 8.013 0 0016 8c0-4.42-3.58-8-8-8z" />
              </svg>
            </a>
          </span>
        </header>

        <Suspense fallback={<AskPanel intro={intro} home={home} />}>
          <SharedAsk searchParams={searchParams} />
        </Suspense>

        <footer className="mt-20 border-t pt-4 font-mono text-[0.7rem] leading-relaxed text-faint">
          Answers are generated by a language model and may contain mistakes; check the linked FIA documents.
          Penalty and driving standards guidelines guide the stewards and are not regulations. Non-commercial
          project, not affiliated with Formula 1, the FIA or any team. Source documents are published by the FIA
          at fia.com. Positions and telemetry from OpenF1 and Jolpica.
        </footer>
      </main>
    </>
  );
}
