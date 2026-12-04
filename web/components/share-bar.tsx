"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";

/** Copy a link that re-asks this question (`/?q=`), or post it on X. */
export function ShareBar({ question }: { question: string }) {
  const [copied, setCopied] = useState(false);
  const url = `${window.location.origin}/?q=${encodeURIComponent(question)}`;
  const post = `https://x.com/intent/post?text=${encodeURIComponent(question)}&url=${encodeURIComponent(url)}`;

  async function copy() {
    await navigator.clipboard.writeText(url);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  }

  return (
    <div className="mt-6 flex gap-2 border-t border-line-soft pt-4">
      <Button type="button" variant="outline" size="sm" onClick={copy}>
        {copied ? "Link copied" : "Copy link"}
      </Button>
      <Button asChild variant="outline" size="sm">
        <a href={post} target="_blank" rel="noreferrer">Post on X</a>
      </Button>
    </div>
  );
}
