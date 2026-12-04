import axios from "axios";
import type { z } from "zod";
// relative with .ts so `node --test` (no path aliases) can load this file
import { askResponseSchema, errorBodySchema, type AskResponse } from "./schemas.ts";

/** Called from the browser, not a Next proxy, so the API's per-IP rate limit sees real client IPs. */
export const api = axios.create({ baseURL: process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000" });

export async function askQuestion(question: string): Promise<AskResponse> {
  return askResponseSchema.parse((await api.post<unknown>("/ask", { question })).data);
}

/** `GET path?ref=`, checked against `schema`; null when the decision has none (404). */
export async function getByRef<T>(path: string, ref: string, schema: z.ZodType<T>): Promise<T | null> {
  try {
    return schema.parse((await api.get<unknown>(path, { params: { ref } })).data);
  } catch (e) {
    if (axios.isAxiosError(e) && e.response?.status === 404) return null;
    throw e;
  }
}

/** The API's error text for 429/503/422, else a generic message (500s are plain text). */
export function errorMessage(error: unknown): string {
  if (!axios.isAxiosError(error)) return "Something went wrong. Please try again later.";
  const status = error.response?.status;
  if (status === undefined) return "Could not reach the server. Please try again later.";
  const body = errorBodySchema.safeParse(error.response?.data);
  if ((status === 429 || status === 503) && body.success) {
    return `${body.data.detail[0].toUpperCase()}${body.data.detail.slice(1)}.`;
  }
  if (status === 422) return "Questions must be 3 to 500 characters.";
  return "Something went wrong. Please try again later.";
}
