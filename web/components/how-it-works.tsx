import type { ReactNode } from "react";
import { articleChip, decisionChip, short } from "@/components/chips";
import { Badge } from "@/components/ui/badge";

const PDF = "https://www.fia.com/system/files/decision-document/";

/** A decision chip as answers show it, linked to its FIA PDF. */
function Ref({ refId, file }: { refId: string; file: string }) {
  return (
    <Badge asChild className={decisionChip}>
      <a href={`${PDF}${file}.pdf`} target="_blank" rel="noreferrer" title={refId}>{short(refId)} ↗</a>
    </Badge>
  );
}

const APP_L = <Badge className={articleChip}>ISC App L Ch IV 2d</Badge>;

/** Real 2026 decisions (checked against the database, Dec 2026); the replies are shortened answers. */
const STEPS: { label: string; title: string; text: string; question: string; reply: ReactNode }[] = [
  {
    label: "Precedents",
    title: "Ask in your own words.",
    text: "Describe the incident. Undercut finds every stewards' decision like it this season.",
    question: "Which race collisions got a 5-second penalty?",
    reply: (
      <>
        <p>Three, all under {APP_L}:</p>
        <ul className="mt-2 grid gap-1.5">
          <li>Hamilton, Belgian GP, lap 1 <Ref refId="2026/Belgian Grand Prix/57" file="2026_belgian_grand_prix_-_infringement_-_car_44_-_causing_a_collision_with_car_63_in_turn_5" /></li>
          <li>Sainz, Hungarian GP, lap 37 <Ref refId="2026/Hungarian Grand Prix/54" file="2026_hungarian_grand_prix_-_infringement_-_car_55_-_collision_with_car_81" /></li>
          <li>Leclerc, São Paulo GP, lap 69 <Ref refId="2026/São Paulo Grand Prix/79" file="2026_sao_paulo_grand_prix_-_infringement_-_car_16_-_causing_a_collision" /></li>
        </ul>
      </>
    ),
  },
  {
    label: "Penalties",
    title: "Was it consistent?",
    text: "What each driver got and under which article, side by side, so you can see whether like was punished like.",
    question: "Were the Mexico City race collision penalties consistent?",
    reply: (
      <>
        <p>Yes. All three got 10 seconds under {APP_L}:</p>
        <ul className="mt-2 grid gap-1.5">
          <li>Russell, lap 1 <Ref refId="2026/Mexico City Grand Prix/70" file="2026_mexico_city_grand_prix_-_infringement_-_car_63_-_causing_a_collision" /></li>
          <li>Hülkenberg, lap 47 <Ref refId="2026/Mexico City Grand Prix/74" file="2026_mexico_city_grand_prix_-_infringement_-_car_27_-_causing_a_collision" /></li>
          <li>Piastri, lap 59 <Ref refId="2026/Mexico City Grand Prix/79" file="2026_mexico_city_grand_prix_-_infringement_-_car_81_-_causing_a_collision" /></li>
        </ul>
      </>
    ),
  },
  {
    label: "Replays",
    title: "Watch the incident.",
    text: "The cars on the track map from 10 seconds before to 6 after, with speed, gear, throttle and brake. Race decisions add the lap-by-lap positions.",
    question: "What did Piastri get for the collision in Canada?",
    reply: (
      <>
        <p>
          A 10-second penalty for the collision with car 23 on lap 12, turn 10{" "}
          <Ref refId="2026/Canadian Grand Prix/100" file="2026_canadian_grand_prix_-_infringement_-_car_81_-_collision_with_car_23" />
        </p>
        <p className="mt-2 font-mono text-xs text-faint">▶ Replay · 16 s · track map, speed, gear, throttle, brake</p>
      </>
    ),
  },
];

/** The landing under the hero: three example exchanges, each a link to ask it for real. */
export function HowItWorks() {
  return (
    <section aria-labelledby="how" className="mt-20">
      <h2 id="how" className="flex items-center gap-2 font-mono text-xs tracking-widest text-flag uppercase">
        <span className="h-3 w-1 bg-flag" aria-hidden />
        How it works
      </h2>
      <ol className="mt-8 grid gap-14 lg:gap-20">
        {STEPS.map((s, i) => (
          <li key={s.label} className="grid items-center gap-6 lg:grid-cols-2 lg:gap-12">
            <div>
              <p className="font-mono text-xs tracking-widest text-faint uppercase">
                {String(i + 1).padStart(2, "0")} · {s.label}
              </p>
              <h3 className="mt-2 font-display text-4xl leading-none font-extrabold uppercase italic lg:text-5xl">{s.title}</h3>
              <p className="mt-3 max-w-[28rem] text-muted-foreground">{s.text}</p>
            </div>
            <div className="rounded-2xl border bg-card/70 p-4 sm:p-5">
              <p className="font-mono text-[0.7rem] tracking-widest text-faint uppercase">You &amp; the stewards · example</p>
              <p className="mt-4 ml-auto w-fit max-w-[85%] rounded-2xl rounded-br-sm bg-accent px-4 py-2.5 text-sm">{s.question}</p>
              <div className="mt-3 max-w-[92%] rounded-2xl rounded-bl-sm border border-flag/25 bg-muted px-4 py-3 text-sm text-muted-foreground [&_li]:text-foreground">
                <p className="mb-1.5 font-mono text-[0.7rem] tracking-widest text-flag uppercase">Stewards&apos; verdict</p>
                {s.reply}
              </div>
              <a href={`/?q=${encodeURIComponent(s.question)}`} className="mt-4 inline-block font-mono text-xs no-underline hover:underline">
                Ask this for real →
              </a>
            </div>
          </li>
        ))}
      </ol>
      <p className="mt-14 font-mono text-xs leading-relaxed text-faint">
        Every answer cites its FIA document numbers and regulation articles, linked to the original PDFs.
      </p>
    </section>
  );
}
