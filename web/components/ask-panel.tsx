"use client";

import { AnswerCard } from "@/components/answer-card";
import { AskForm } from "@/components/ask-form";
import { useAsk } from "@/hooks/use-ask";
import { errorMessage } from "@/lib/api";

/** The question box and what it returns: a status line while waiting, then the answer or an error. */
export function AskPanel() {
  const ask = useAsk();
  return (
    <>
      <AskForm pending={ask.isPending} onAsk={(q) => ask.mutate(q)} />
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
