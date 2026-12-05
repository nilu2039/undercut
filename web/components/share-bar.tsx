"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { track } from "@/lib/analytics";

/** Copy a link that re-asks this question (`/?q=`), or post it on X. */
export function ShareBar({ question }: { question: string }) {
  const [copied, setCopied] = useState(false);
  const url = `${window.location.origin}/?q=${encodeURIComponent(question)}`;
  const post = `https://x.com/intent/post?text=${encodeURIComponent(question)}&url=${encodeURIComponent(url)}`;

  async function copy() {
    await navigator.clipboard.writeText(url);
    track("share_link_copied");
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  }

  return (
    <div className="mt-8 flex flex-wrap items-center gap-2 border-t pt-5">
      <span className="mr-auto font-mono text-xs tracking-widest text-faint uppercase">Disagree with the stewards? Share it</span>
      <Button type="button" variant="outline" size="sm" className="rounded-full font-mono text-xs" onClick={copy}>
        {copied ? "Link copied" : "Copy link"}
      </Button>
      <Button asChild size="sm" className="rounded-full font-mono text-xs">
        <a
          href={post}
          target="_blank"
          rel="noreferrer"
          className="text-white no-underline"
          onClick={() => track("answer_shared_on_x")}
        >
          Post on X
        </a>
      </Button>
    </div>
  );
}
