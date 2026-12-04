"use client";

import { useEffect, useRef, useState } from "react";

type Series = { t: number[] } & Record<string, number[]>;
export type Replay = {
  ref: string;
  at: string;
  message: string;
  turn: number | null;
  lap: number | null;
  timing: "race_control" | "closest_approach" | "minute";
  track: number[][];
  cars: {
    car_number: number;
    driver_code: string;
    pos: { t: number[]; x: number[]; y: number[] };
    tel: { t: number[]; speed: number[]; throttle: number[]; brake: number[]; gear: number[] };
  }[];
};

const SERIES = ["var(--series-1)", "var(--series-2)", "var(--series-3)"];
const TIMING: Record<Replay["timing"], string> = {
  race_control: "0 s is race control's time for the incident.",
  closest_approach: "Race control gave no time: 0 s is where the cars were closest in the minute the decision gives.",
  minute: "Race control gave no time: only the minute is known, and 0 s is its middle.",
};
const PAD = 400; // track units (decimetres) around the cars' paths

/** Value of `key` at time `t`, linearly interpolated between samples (positions arrive ~4 times a second);
 * the first or last sample within half a second of either end. */
function at(s: Series, key: string, t: number): number | null {
  const ts = s.t;
  if (!ts.length || t < ts[0] - 0.5 || t > ts[ts.length - 1] + 0.5) return null;
  if (t <= ts[0]) return s[key][0];
  if (t >= ts[ts.length - 1]) return s[key][ts.length - 1];
  const i = ts.findIndex((v) => v >= t);
  if (i <= 0) return s[key][Math.max(i, 0)];
  const f = (t - ts[i - 1]) / (ts[i] - ts[i - 1] || 1);
  return s[key][i - 1] + f * (s[key][i] - s[key][i - 1]);
}

/** The latest sample at or before `t` (for stepwise values: gear, brake). */
function last(s: Series, key: string, t: number): number | null {
  let v: number | null = null;
  for (let i = 0; i < s.t.length && s.t[i] <= t; i++) v = s[key][i];
  return v;
}

export function ReplayPlayer({ data }: { data: Replay }) {
  const cars = data.cars.slice(0, SERIES.length);
  const allT = cars.flatMap((c) => c.pos.t);
  const [t0, t1] = [Math.min(...allT), Math.max(...allT)];
  const [t, setT] = useState(t0);
  const [playing, setPlaying] = useState(true);
  const frame = useRef<number | null>(null);

  useEffect(() => {
    if (!playing) return;
    let prev = performance.now();
    const tick = (now: number) => {
      const dt = (now - prev) / 1000;
      prev = now;
      setT((cur) => {
        const next = cur + dt;
        if (next >= t1) {
          setPlaying(false);
          return t1;
        }
        return next;
      });
      frame.current = requestAnimationFrame(tick);
    };
    frame.current = requestAnimationFrame(tick);
    return () => {
      if (frame.current) cancelAnimationFrame(frame.current);
    };
  }, [playing, t1]);

  // zoom to where the cars went; the track outline runs through and past the frame
  const xs = cars.flatMap((c) => c.pos.x);
  const ys = cars.flatMap((c) => c.pos.y.map((v) => -v)); // SVG y points down
  const [minX, maxX, minY, maxY] = [Math.min(...xs) - PAD, Math.max(...xs) + PAD, Math.min(...ys) - PAD, Math.max(...ys) + PAD];
  const size = Math.max(maxX - minX, maxY - minY);
  const view = `${(minX + maxX - size) / 2} ${(minY + maxY - size) / 2} ${size} ${size}`;
  const unit = size / 300; // one screen-ish pixel in track units
  const track = data.track.map(([x, y]) => `${x},${-y}`).join(" ");

  // speed chart
  const W = 320, H = 120, L = 34, B = 18;
  const maxSpeed = Math.max(...cars.flatMap((c) => c.tel.speed), 100);
  const sx = (v: number) => L + ((v - t0) / (t1 - t0 || 1)) * (W - L - 6);
  const sy = (v: number) => 6 + (1 - v / maxSpeed) * (H - B - 6);

  return (
    <figure className="replay">
      <figcaption>
        {data.message}
        <span className="muted">
          {" "}· {data.lap ? `lap ${data.lap} · ` : ""}{TIMING[data.timing]} Positions and telemetry from OpenF1, about 4
          samples a second.
        </span>
      </figcaption>
      <ul className="legend" aria-label="Cars">
        {cars.map((c, i) => (
          <li key={c.car_number}>
            <span className="swatch" style={{ background: SERIES[i] }} />
            {c.driver_code} (car {c.car_number})
          </li>
        ))}
      </ul>
      <div className="replay-grid">
        <svg className="replay-map" viewBox={view} role="img" aria-label={`Track map around turn ${data.turn ?? "?"}`}>
          {track && <polyline points={track} className="track" style={{ strokeWidth: unit * 14 }} />}
          {cars.map((c, i) => {
            const pts = c.pos.t.map((_, j) => `${c.pos.x[j]},${-c.pos.y[j]}`).join(" ");
            const x = at(c.pos, "x", t), y = at(c.pos, "y", t);
            return (
              <g key={c.car_number}>
                <polyline points={pts} className="trail" style={{ stroke: SERIES[i], strokeWidth: unit * 2 }} />
                {x !== null && y !== null && (
                  <>
                    <circle cx={x} cy={-y} r={unit * 6} style={{ fill: SERIES[i], stroke: "var(--card)", strokeWidth: unit * 2 }} />
                    <text x={x + unit * 9} y={-y + unit * (4 + 13 * i)} className="car-label" style={{ fontSize: unit * 12 }}>{c.driver_code}</text>
                  </>
                )}
              </g>
            );
          })}
        </svg>
        <div>
          <svg className="speed" viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Speed of each car over the replay">
            {[0, Math.round(maxSpeed / 100) * 50, Math.round(maxSpeed / 100) * 100].map((v) => (
              <g key={v}>
                <line x1={L} x2={W - 6} y1={sy(v)} y2={sy(v)} className="grid" />
                <text x={L - 4} y={sy(v) + 3} className="axis" textAnchor="end">{v}</text>
              </g>
            ))}
            <text x={L} y={H - 4} className="axis">{t0.toFixed(0)} s</text>
            <text x={sx(0)} y={H - 4} className="axis" textAnchor="middle">0</text>
            <text x={W - 6} y={H - 4} className="axis" textAnchor="end">+{t1.toFixed(0)} s</text>
            {cars.map((c, i) => (
              <polyline key={c.car_number} className="speed-line" style={{ stroke: SERIES[i] }}
                points={c.tel.t.map((v, j) => `${sx(v)},${sy(c.tel.speed[j])}`).join(" ")} />
            ))}
            <line x1={sx(0)} x2={sx(0)} y1={6} y2={H - B} className="zero" />
            <line x1={sx(t)} x2={sx(t)} y1={6} y2={H - B} className="playhead" />
          </svg>
          <table className="readout">
            <thead>
              <tr><th scope="col">Car</th><th scope="col">km/h</th><th scope="col">Gear</th><th scope="col">Throttle</th><th scope="col">Brake</th></tr>
            </thead>
            <tbody>
              {cars.map((c, i) => {
                const speed = at(c.tel, "speed", t), throttle = at(c.tel, "throttle", t);
                const brake = last(c.tel, "brake", t), gear = last(c.tel, "gear", t);
                return (
                  <tr key={c.car_number}>
                    <th scope="row"><span className="swatch" style={{ background: SERIES[i] }} />{c.driver_code}</th>
                    <td>{speed === null ? "–" : Math.round(speed)}</td>
                    <td>{gear ?? "–"}</td>
                    <td><span className="bar"><span style={{ width: `${throttle ?? 0}%` }} /></span></td>
                    <td>{brake ? "on" : "off"}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>
      <div className="controls">
        <button type="button" onClick={() => { if (t >= t1) setT(t0); setPlaying(!playing); }}>
          {playing ? "Pause" : t >= t1 ? "Replay" : "Play"}
        </button>
        <input type="range" min={t0} max={t1} step={0.05} value={t} aria-label="Time"
          onChange={(e) => { setPlaying(false); setT(Number(e.target.value)); }} />
        <span className="time">{t >= 0 ? "+" : ""}{t.toFixed(1)} s</span>
      </div>
    </figure>
  );
}
