import assert from "node:assert/strict";
import { test } from "node:test";
import { toBlocks, toItem } from "./blocks.ts";

test("splits an answer into paragraphs, headings and lists", () => {
  const answer = "Yes, broadly consistent.\n\nRelevant decisions:\n- a [X]\n- b\n\n1. c\n\n2. d\nDone.";
  assert.deepEqual(toBlocks(answer), [
    { kind: "p", text: "Yes, broadly consistent." },
    { kind: "h", text: "Relevant decisions" },
    { kind: "list", start: null, items: ["a [X]", "b"] },
    { kind: "list", start: 1, items: ["c", "d"] },
    { kind: "p", text: "Done." },
  ]);
});

test("a list item becomes tag, subject, body and refs", () => {
  const item = toItem(
    "Race: Kimi Antonelli, Barcelona — lap deleted [2026/Barcelona/66; ISC 12.4.1e]; then **5 s** [2026/Barcelona/67].",
  );
  assert.equal(item.tag, "Race");
  assert.equal(item.subject, "Kimi Antonelli, Barcelona");
  assert.deepEqual(item.refs, ["2026/Barcelona/66", "ISC 12.4.1e", "2026/Barcelona/67"]);
  assert.deepEqual(item.body, [
    { text: "lap deleted; then ", bold: false },
    { text: "5 s", bold: true },
    { text: ".", bold: false },
  ]);
});

test("an item with no tag or subject keeps its text", () => {
  assert.deepEqual(toItem("**One 5-second time penalty** [A]"), {
    tag: undefined,
    subject: undefined,
    body: [{ text: "One 5-second time penalty", bold: true }],
    refs: ["A"],
  });
});

test("removed citations leave no stray spaces or commas", () => {
  assert.deepEqual(toItem("e.g. Australia FP1 [A], [B], [C], and others [D] ."), {
    tag: undefined,
    subject: undefined,
    body: [{ text: "e.g. Australia FP1, and others.", bold: false }],
    refs: ["A", "B", "C", "D"],
  });
  assert.deepEqual(toItem("**No further action** where fault was shared [A]; [B]; [C]; [D].").body, [
    { text: "No further action", bold: true },
    { text: " where fault was shared.", bold: false },
  ]);
  assert.deepEqual(toItem("applied [A]; [B]").body, [{ text: "applied", bold: false }]);
});

test("a title that takes an opening ** keeps the rest's bold right; an article after 'under' stays inline", () => {
  const item = toItem("**Las Vegas – Car 6, Race**: **10 s** under **[B5.13.2]**. [2026/Las Vegas Grand Prix/64; B5.13.2]");
  assert.equal(item.subject, "Las Vegas");
  assert.deepEqual(item.body, [
    { text: "Car 6, Race", bold: true },
    { text: ": ", bold: false },
    { text: "10 s", bold: true },
    { text: " under ", bold: false },
    { ref: "B5.13.2" },
    { text: ".", bold: false },
  ]);
  assert.deepEqual(item.refs, ["2026/Las Vegas Grand Prix/64"]);
});
