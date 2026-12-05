import posthog from "posthog-js";

/** The one place the app talks to its analytics provider (initialised in `instrumentation-client.ts`).
 * Switching providers means changing this file and that one; components only call `track` / `trackError`. */
export function track(event: string, properties?: Record<string, string | number | boolean | null>) {
  posthog.capture(event, properties);
}

export function trackError(error: unknown) {
  posthog.captureException(error);
}
