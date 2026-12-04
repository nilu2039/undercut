import assert from "node:assert/strict";
import { test } from "node:test";
import { splitCitations } from "./cite.ts";

test("splits text and grouped refs", () => {
  assert.deepEqual(splitCitations("Hadjar got 10 s [2026/Las Vegas Grand Prix/64; B5.13.2]."), [
    { text: "Hadjar got 10 s " },
    { ref: "2026/Las Vegas Grand Prix/64" },
    { ref: "B5.13.2" },
    { text: "." },
  ]);
  assert.deepEqual(splitCitations("no refs"), [{ text: "no refs" }]);
});
