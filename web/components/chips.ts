// Plain module (no "use client") so server components can use these too.
const chip = "rounded-md px-1.5 py-0 font-mono text-[0.72rem] font-medium";
export const decisionChip = `${chip} bg-link-tint text-[var(--accent)] no-underline hover:bg-primary hover:text-white`;
export const articleChip = `${chip} bg-accent text-muted-foreground`;

/** "2026/Canadian Grand Prix/98" -> "Canadian GP · 98"; the full ref stays in the tooltip. */
export function short(ref: string): string {
  const [, event, n] = ref.split("/");
  return event && n ? `${event.replace(" Grand Prix", " GP")} · ${n}` : ref;
}
