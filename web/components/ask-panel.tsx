"use client";

import { useEffect, useRef } from "react";
import { AnswerCard } from "@/components/answer-card";
import { AskForm } from "@/components/ask-form";
import { useAsk } from "@/hooks/use-ask";
import { errorMessage } from "@/lib/api";
import { questionSchema } from "@/lib/schemas";

/** The question box and what it returns: a status line while waiting, then the answer or an error.
 * A shared link (`/?q=`) asks its question on load; every question asked goes into the address bar. */
export function AskPanel({ initialQuestion }: { initialQuestion?: string }) {
  const ask = useAsk();
  const asked = useRef(false);

  function onAsk(q: string) {
    window.history.replaceState(null, "", `/?q=${encodeURIComponent(q)}`);
    ask.mutate(q);
  }

  useEffect(() => {
    const q = questionSchema.safeParse(initialQuestion);
    if (asked.current || !q.success) return; // the ref stops Strict Mode's second run asking twice
    asked.current = true;
    ask.mutate(q.data);
  }, [initialQuestion, ask]);

  return (
    <>
      <AskForm initialQuestion={initialQuestion} pending={ask.isPending} onAsk={onAsk} />
      {ask.isPending && (
        <p className="mt-6 text-sm text-muted-foreground" role="status">
          Reading the decisions. This takes about 10 seconds.
        </p>
      )}
      {ask.isError && (
        <p className="mt-6 rounded-xl border bg-card px-4 py-3 text-sm text-destructive" role="alert">
          {errorMessage(ask.error)}
        </p>
      )}
      {ask.data && <AnswerCard data={ask.data} />}
    </>
  );
}
