import axios from "axios";
import type { AskResponse } from "@/lib/types";

/** Called from the browser, not a Next proxy, so the API's per-IP rate limit sees real client IPs. */
export const api = axios.create({ baseURL: process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000" });

export async function askQuestion(question: string): Promise<AskResponse> {
  return (await api.post<AskResponse>("/ask", { question })).data;
}

/** `GET path?ref=`; null when the decision has none (404). */
export async function getByRef<T>(path: string, ref: string): Promise<T | null> {
  try {
    return (await api.get<T>(path, { params: { ref } })).data;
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
  const detail: unknown = (error.response?.data as { detail?: unknown } | undefined)?.detail;
  if ((status === 429 || status === 503) && typeof detail === "string" && detail) {
    return `${detail[0].toUpperCase()}${detail.slice(1)}.`;
  }
  if (status === 422) return "Questions must be 3 to 500 characters.";
  return "Something went wrong. Please try again later.";
}
