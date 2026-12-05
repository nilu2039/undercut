import { TrackCanvas } from "@/components/track-canvas";

// British GP decision 71, the circuit drawn behind it
const QUESTION = "Was Albon's 10 second penalty for the lap 1 collision at the British GP consistent with other collisions?";

/** The landing hero's right side: the track canvas with a race-control message over it that asks a real case. */
export function TrackPanel() {
  return (
    <div className="relative h-[32rem] overflow-hidden rounded-3xl border bg-[radial-gradient(circle_at_50%_35%,#15181d,#0a0b0d)] lg:h-[40rem]">
      <TrackCanvas className="absolute inset-0 size-full touch-pan-y" />
      <p className="pointer-events-none absolute top-4 left-5 font-mono text-[0.7rem] leading-relaxed tracking-widest text-faint uppercase">
        Track map · British GP
        <br />
        Nudge a car off line
      </p>
      <div className="absolute inset-x-4 bottom-4 rounded-2xl border border-white/10 bg-card/55 p-4 shadow-[0_20px_60px_-20px_rgb(0_0_0/0.9)] backdrop-blur-md sm:inset-x-8 sm:bottom-8 sm:p-5">
        <p className="flex items-center gap-2 font-mono text-xs tracking-widest text-flag uppercase">
          <span className="h-3 w-1 bg-flag" aria-hidden />
          Race control · Lap 1
        </p>
        <p className="mt-2 font-mono text-sm text-foreground uppercase">Car 23 · Collision with car 87 · Turn 6 · 10 s penalty</p>
        <p className="mt-1 text-sm text-muted-foreground">Was that fair? Undercut checks it against every case like it.</p>
        {/* eslint-disable-next-line @next/next/no-html-link-for-pages -- a full load asks ?q= like a shared link */}
        <a
          href={`/?q=${encodeURIComponent(QUESTION)}`}
          className="mt-4 inline-flex h-10 items-center rounded-full border border-primary px-5 font-display text-base font-bold tracking-wide text-foreground uppercase italic no-underline transition-colors hover:bg-primary hover:text-primary-foreground"
        >
          Ask about it →
        </a>
      </div>
    </div>
  );
}
