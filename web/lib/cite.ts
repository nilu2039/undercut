export type Piece = { text: string } | { ref: string };

/** Split an answer into text and refs: "x [A, B] y" -> x, A, B, y (same rule as answer.inline_refs). */
export function splitCitations(answer: string): Piece[] {
  return answer.split(/\[([^[\]]+)\]/).flatMap((part, i): Piece[] =>
    i % 2 === 0
      ? part ? [{ text: part }] : []
      : part.split(/[,;]/).map((r) => ({ ref: r.trim() })).filter((p) => p.ref),
  );
}
