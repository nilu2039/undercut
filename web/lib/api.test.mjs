import assert from "node:assert/strict";
import { test } from "node:test";
import { AxiosError } from "axios";
import { errorMessage } from "./api.ts";

const failed = (status, data) => new AxiosError("x", "ERR", undefined, undefined, { status, data });

test("error messages", () => {
  assert.equal(errorMessage(failed(429, { detail: "limit reached: 5 new questions at once, then 30 per hour; try again in a few minutes" })), "Limit reached: 5 new questions at once, then 30 per hour; try again in a few minutes.");
  assert.equal(errorMessage(failed(503, { detail: "" })), "Something went wrong. Please try again later.");
  assert.equal(errorMessage(failed(422, {})), "Questions must be 3 to 500 characters.");
  assert.equal(errorMessage(new AxiosError("Network Error")), "Could not reach the server. Please try again later.");
  assert.equal(errorMessage(new Error("boom")), "Something went wrong. Please try again later.");
});
