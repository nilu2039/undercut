import assert from "node:assert/strict";
import { test } from "node:test";
import { askResponseSchema, questionSchema } from "./schemas.ts";

test("question is trimmed and 3 to 500 characters", () => {
  assert.equal(questionSchema.parse("  why?  "), "why?");
  assert.equal(questionSchema.safeParse(" ab ").success, false);
  assert.equal(questionSchema.safeParse("x".repeat(501)).success, false);
});

test("ask response rejects a wrong shape", () => {
  const ok = { question: "q", answer: "a", cited_decisions: [{ ref: "r", title: null, url: null }], cited_articles: [], cached: false };
  assert.deepEqual(askResponseSchema.parse(ok), ok);
  assert.equal(askResponseSchema.safeParse({ ...ok, cited_decisions: [{ ref: "r" }] }).success, false);
});
