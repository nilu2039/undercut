import assert from "node:assert/strict";
import { test } from "node:test";
import { splitCitations } from "./cite.ts";

test("splits text and grouped refs", () => {
  assert.deepEqual(splitCitations("Hadjar got 10 s [2026/Las Vegas Grand Prix/64; B5.13.2]."), [
    { text: "Hadjar got 10 s ", bold: false },
    { ref: "2026/Las Vegas Grand Prix/64" },
    { ref: "B5.13.2" },
    { text: ".", bold: false },
  ]);
  assert.deepEqual(splitCitations("no refs"), [{ text: "no refs", bold: false }]);
});

test("**bold** becomes a flag, also when it wraps a citation", () => {
  assert.deepEqual(splitCitations("a **5 s** under **[B1.8.5]**."), [
    { text: "a ", bold: false },
    { text: "5 s", bold: true },
    { text: " under ", bold: false },
    { ref: "B1.8.5" },
    { text: ".", bold: false },
  ]);
});
