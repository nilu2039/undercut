"use client";

import { useState, type FormEvent } from "react";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { questionSchema } from "@/lib/schemas";

const EXAMPLES = [
  "What penalties were given for driving unnecessarily slowly in 2026?",
  "Were track limits penalties consistent this season?",
  "What did Hadjar get in Las Vegas, and under which article?",
];

export function AskForm({ initialQuestion = "", pending, onAsk }: {
  initialQuestion?: string;
  pending: boolean;
  onAsk: (question: string) => void;
}) {
  const [question, setQuestion] = useState(initialQuestion);
  const parsed = questionSchema.safeParse(question);

  function onSubmit(e: FormEvent) {
    e.preventDefault();
    if (parsed.success && !pending) onAsk(parsed.data);
  }

  return (
    <>
      <form onSubmit={onSubmit} className="mt-8 grid gap-2 rounded-[20px] border bg-card p-3 focus-within:border-faint">
        <label htmlFor="q" className="px-1 text-sm text-muted-foreground">Your question</label>
        <Textarea
          id="q"
          value={question}
          maxLength={500}
          placeholder="e.g. What penalties were given for unsafe releases?"
          onChange={(e) => setQuestion(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) onSubmit(e);
          }}
          className="min-h-20 resize-y rounded-none border-0 bg-transparent p-1 text-base shadow-none placeholder:text-faint focus-visible:ring-0 md:text-base dark:bg-transparent"
        />
        <Button type="submit" size="lg" className="justify-self-end rounded-lg text-base" disabled={pending || !parsed.success}>
          {pending ? "Searching decisions…" : "Ask"}
        </Button>
      </form>

      <div className="mt-4 flex flex-wrap gap-2">
        {EXAMPLES.map((q) => (
          <Button
            key={q}
            type="button"
            variant="secondary"
            disabled={pending}
            onClick={() => { setQuestion(q); onAsk(q); }}
            className="h-auto rounded-full border border-line-soft px-3.5 py-2 text-left font-normal leading-snug whitespace-normal hover:bg-accent"
          >
            {q}
          </Button>
        ))}
      </div>
    </>
  );
}
