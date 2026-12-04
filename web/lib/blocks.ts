// relative with .ts so `node --test` (no path aliases) can load this file
import { splitCitations, type Piece } from "./cite.ts";

/** An answer's layout: the model writes plain lines, "Heading:" lines and "- " / "1. " list lines. */
export type Block =
  | { kind: "p"; text: string }
  | { kind: "h"; text: string }
  | { kind: "list"; start: number | null; items: string[] }; // start: first number of a numbered list

const ITEM = /^(?:(\d+)[.)]|[-*•])\s+/;

export function toBlocks(answer: string): Block[] {
  const blocks: Block[] = [];
  let gap = false; // a blank line ends a bullet list; numbered items often have blank lines between them
  for (const raw of answer.split("\n")) {
    const line = raw.trim();
    if (!line) {
      gap = true;
      continue;
    }
    const m = ITEM.exec(line);
    if (m) {
      const last = blocks.at(-1);
      const item = line.slice(m[0].length);
      const start = m[1] ? Number(m[1]) : null;
      if (last?.kind === "list" && (!gap || (start !== null && last.start !== null))) last.items.push(item);
      else blocks.push({ kind: "list", start, items: [item] });
    } else if (line.endsWith(":") && line.length <= 90 && !line.includes("[")) {
      blocks.push({ kind: "h", text: line.slice(0, -1).replaceAll("**", "") });
    } else {
      blocks.push({ kind: "p", text: line });
    }
    gap = false;
  }
  return blocks;
}

/** A list item split for a card: "Sprint: Kimi Antonelli, Miami — 5 s penalty [ref]" -> tag "Sprint",
 * subject "Kimi Antonelli, Miami", body "5 s penalty", refs [ref]. Each part is optional. */
export type Item = { tag?: string; subject?: string; body: Piece[]; refs: string[] };

/** Odd number of `**` in a stripped prefix: the rest starts inside bold. */
const opensBold = (s: string) => s.split("**").length % 2 === 0;

export function toItem(text: string): Item {
  let rest = text;
  let tag: string | undefined;
  const t = /^\*{0,2}([^:[\]*—–]{2,40}?)\*{0,2}:\s+/.exec(rest); // a session name: "Sprint Qualifying"
  if (t) [tag, rest] = [t[1].trim(), (opensBold(t[0]) ? "**" : "") + rest.slice(t[0].length)];
  let subject: string | undefined;
  const s = /^([^[\]—–]{3,70}?)\s+[—–]\s+/.exec(rest);
  if (s) [subject, rest] = [s[1].replaceAll("**", "").trim(), (opensBold(s[0]) ? "**" : "") + rest.slice(s[0].length)];
  return { tag, subject, ...pullRefs(rest) };
}

/** Text with its citations pulled out into a list, except an article right after "under", which the sentence
 * needs; the separators the removed citations leave are tidied away. */
export function pullRefs(rest: string): { body: Piece[]; refs: string[] } {
  const refs: string[] = [];
  const body: Piece[] = [];
  for (const p of splitCitations(rest)) {
    const prev = body.at(-1);
    if ("ref" in p) {
      if (!p.ref.includes("/") && prev && "text" in prev && /\bunder\s*$/.test(prev.text)) body.push(p);
      else if (!refs.includes(p.ref)) refs.push(p.ref);
    } else if (prev && "text" in prev && prev.bold === p.bold) prev.text += p.text;
    else body.push({ ...p });
  }
  // tidy the separators removed citations leave: "infringement [x]; then", "e.g. A [x], [y], and", "applied [x]; [y]."
  for (const p of body) {
    if ("text" in p) {
      p.text = p.text
        .replace(/\s*([,;])(?:\s*[,;])+/g, "$1") // a run of separators -> the first
        .replace(/\s*[,;]\s*(?=[.)]|$)/g, "") // a separator with nothing after it
        .replace(/\s+(?=[.,;:)])/g, "")
        .replace(/ {2,}/g, " ");
    }
  }
  const last = body.at(-1);
  if (last && "text" in last) last.text = last.text.trimEnd();
  const inline = new Set(body.flatMap((p) => ("ref" in p ? [p.ref] : [])));
  return { body: body.filter((p) => !("text" in p) || p.text), refs: refs.filter((r) => !inline.has(r)) };
}
