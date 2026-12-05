"use client";

import axios from "axios";
import { useEffect, useRef, type ReactNode } from "react";
import { AnswerCard } from "@/components/answer-card";
import { AskForm } from "@/components/ask-form";
import { StartLights } from "@/components/start-lights";
import { useAsk } from "@/hooks/use-ask";
import { track } from "@/lib/analytics";
import { errorMessage } from "@/lib/api";
import { questionSchema } from "@/lib/schemas";

/** The question box and what it returns: a status line while waiting, then the answer or an error.
 * A shared link (`/?q=`) asks its question on load; every question asked goes into the address bar.
 * On wide screens, once a question is asked, `intro` and the box become a sticky left pane beside the answer
 * (`data-split`, which the page and hero read through `has-`/`group-` variants).
 * `aside` (beside the box from `lg`, under it on phones) and `home` (under both) show only on the landing
 * (`data-landing`): not once a question is asked or a shared link loads. */
export function AskPanel({ initialQuestion, intro, aside, home }: {
  initialQuestion?: string;
  intro?: ReactNode;
  aside?: ReactNode;
  home?: ReactNode;
}) {
  const ask = useAsk();
  const asked = useRef(false);

  // Typed and shared-link questions both go through here, so both are counted with their outcome.
  function run(q: string, source: "form" | "shared_link") {
    track("question_submitted", { source, question: q, question_length: q.length });
    ask.mutate(q, {
      onSuccess: (data) => track("answer_received", { source, cached: data.cached, cited_decisions: data.cited_decisions.length }),
      onError: (error) => track("answer_failed", { source, status: axios.isAxiosError(error) ? error.response?.status ?? null : null }),
    });
  }

  function onAsk(q: string) {
    window.history.replaceState(null, "", `/?q=${encodeURIComponent(q)}`);
    run(q, "form");
  }

  const landing = ask.isIdle && !initialQuestion;

  useEffect(() => {
    const q = questionSchema.safeParse(initialQuestion);
    if (asked.current || !q.success) return; // the ref stops Strict Mode's second run asking twice
    asked.current = true;
    run(q.data, "shared_link");
    // eslint-disable-next-line react-hooks/exhaustive-deps -- once per page load (the ref); `run` is new every render
  }, [initialQuestion, ask]);

  return (
    <div
      data-split={ask.isIdle ? undefined : ""}
      data-landing={landing ? "" : undefined}
      className="group lg:data-landing:grid lg:data-landing:grid-cols-2 lg:data-landing:items-center lg:data-landing:gap-x-12 lg:data-split:grid lg:data-split:grid-cols-[22rem_minmax(0,1fr)] lg:data-split:items-start lg:data-split:gap-10"
    >
      <div className="lg:group-data-split:sticky lg:group-data-split:top-0 lg:group-data-split:max-h-dvh lg:group-data-split:overflow-y-auto lg:group-data-split:pb-6">
        {intro}
        <AskForm initialQuestion={initialQuestion} pending={ask.isPending} onAsk={onAsk} />
      </div>
      {landing && <div className="mt-10 lg:mt-0">{aside}</div>}
      <div className="min-w-0 lg:group-data-landing:col-span-2">
        {landing && home}
        {ask.isPending && <StartLights />}
        {ask.isError && (
          <p className="mt-8 rounded-xl border border-destructive/40 bg-card px-4 py-3 text-sm text-destructive" role="alert">
            {errorMessage(ask.error)}
          </p>
        )}
        {ask.data && <AnswerCard data={ask.data} />}
      </div>
    </div>
  );
}
