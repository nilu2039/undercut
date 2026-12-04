export type Piece = { text: string; bold: boolean } | { ref: string };

/** Split an answer into text and refs: "x [A, B] y" -> x, A, B, y (same rule as answer.inline_refs).
 * The model writes Markdown `**bold**`, sometimes around a citation, so `**` toggles bold across pieces. */
export function splitCitations(answer: string): Piece[] {
  let bold = false;
  return answer.split(/\[([^[\]]+)\]/).flatMap((part, i): Piece[] =>
    i % 2 === 0
      ? part.split("**").flatMap((text, j) => {
          if (j > 0) bold = !bold;
          return text ? [{ text, bold }] : [];
        })
      : part.split(/[,;]/).map((r) => ({ ref: r.trim() })).filter((p) => p.ref),
  );
}
