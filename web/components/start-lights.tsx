"use client";

import { useEffect, useState } from "react";

const STEPS = ["Pulling the stewards' decisions", "Checking the regulations", "Comparing precedents", "Writing the verdict"];

/** Waiting state for /ask (~10 s): five start lights and what the answer pipeline is doing, roughly. */
export function StartLights() {
  const [step, setStep] = useState(0);
  useEffect(() => {
    const id = setInterval(() => setStep((s) => Math.min(s + 1, STEPS.length - 1)), 2800);
    return () => clearInterval(id);
  }, []);
  return (
    <div className="rise mt-10 flex flex-col items-center gap-4 rounded-2xl border bg-card/60 px-6 py-8" role="status">
      <div className="lights" aria-hidden>
        <span /><span /><span /><span /><span />
      </div>
      <p className="font-mono text-sm tracking-wide text-muted-foreground uppercase">{STEPS[step]}…</p>
    </div>
  );
}
