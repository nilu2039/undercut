"use client";

import { useEffect, useRef } from "react";

/** British GP outline from the track_outlines table, every 3rd point, scaled to 0–1000 (y up, as OpenF1). */
const TRACK: [number, number][] = [[49,331],[68,357],[95,393],[110,415],[129,444],[145,465],[170,488],[195,499],[225,501],[269,496],[312,502],[344,522],[363,541],[382,559],[396,570],[412,580],[424,581],[437,574],[444,564],[447,549],[451,528],[459,518],[479,518],[486,526],[493,541],[498,556],[501,578],[499,606],[485,634],[468,653],[437,678],[408,702],[374,731],[345,757],[320,778],[289,806],[260,831],[238,850],[212,868],[192,874],[174,873],[150,854],[145,838],[144,818],[141,805],[129,791],[115,787],[104,790],[95,799],[91,809],[89,829],[92,845],[100,865],[116,894],[131,914],[151,936],[184,959],[215,972],[242,978],[269,982],[302,985],[333,989],[360,992],[397,996],[433,1000],[462,996],[493,978],[510,954],[518,934],[528,895],[533,867],[537,836],[539,803],[540,775],[545,729],[552,705],[567,665],[572,637],[568,615],[559,576],[560,553],[568,532],[581,510],[586,492],[584,474],[557,438],[539,429],[513,405],[500,388],[484,358],[471,331],[453,295],[441,269],[425,237],[408,202],[391,165],[378,139],[359,102],[339,66],[321,36],[305,17],[287,5],[259,0],[238,6],[221,20],[205,43],[185,76],[171,97],[154,119],[136,141],[121,158],[107,174],[96,182],[76,185],[65,179],[48,171],[35,174],[21,183],[8,201],[0,227],[0,246],[9,276],[29,305]];

const LAP_SECONDS = 16;
const REACH = 70; // px: how near the pointer must come to push a car
const CARS = [
  // the three replay series colours, then a grey field
  { color: "--series-1", lead: 0 },
  { color: "--series-2", lead: 0.04 },
  { color: "--series-3", lead: 0.09 },
  ...[0.17, 0.24, 0.33, 0.45, 0.58, 0.7, 0.82].map((lead) => ({ color: "--muted", lead })),
];

type Car = { s: number; pace: number; off: number; offV: number; flag: number; color: string; trail: [number, number][] };

/** Landing-page decoration: cars lapping a circuit; the pointer nudges them off line and race control
 * flags them yellow until they settle. A still frame under prefers-reduced-motion. */
export function TrackCanvas({ className }: { className?: string }) {
  const ref = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const canvas = ref.current;
    const ctx = canvas?.getContext("2d");
    if (!canvas || !ctx) return;
    const css = getComputedStyle(canvas);
    const colour = (v: string) => css.getPropertyValue(v).trim();
    const [trackColour, flagColour] = [colour("--context"), colour("--flag")];
    const pointer = { x: -1e4, y: -1e4 };
    let pts: [number, number][] = [];
    let cum: number[] = [];
    let length = 1;
    const cars: Car[] = CARS.map((c, i) => ({
      s: 1 - c.lead, pace: 1 + (i % 3) * 0.015 - i * 0.004, off: 0, offV: 0, flag: 0, color: colour(c.color), trail: [],
    }));

    function fit() {
      const dpr = window.devicePixelRatio || 1;
      const { width, height } = canvas!.getBoundingClientRect();
      canvas!.width = width * dpr;
      canvas!.height = height * dpr;
      ctx!.setTransform(dpr, 0, 0, dpr, 0, 0);
      const [pad, bottom] = [36, height * 0.25]; // more room at the bottom, where the race-control card sits
      const scale = Math.min((width - 2 * pad) / 586, (height - pad - bottom) / 1000);
      const [ox, oy] = [(width - 586 * scale) / 2, (height - bottom + pad + 1000 * scale) / 2];
      pts = TRACK.map(([x, y]) => [ox + x * scale, oy - y * scale]);
      pts.push(pts[0]);
      cum = [0];
      for (let i = 1; i < pts.length; i++) cum.push(cum[i - 1] + Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]));
      length = cum[cum.length - 1];
      for (const car of cars) car.trail = [];
    }

    /** Point and unit normal at fraction s (0–1) of the lap. */
    function at(s: number): [number, number, number, number] {
      const d = (((s % 1) + 1) % 1) * length;
      let i = 1;
      while (i < cum.length - 1 && cum[i] < d) i++;
      const [a, b] = [pts[i - 1], pts[i]];
      const seg = cum[i] - cum[i - 1] || 1;
      const t = (d - cum[i - 1]) / seg;
      return [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, -(b[1] - a[1]) / seg, (b[0] - a[0]) / seg];
    }

    function step(dt: number) {
      for (const car of cars) {
        car.s += (car.pace * dt) / LAP_SECONDS;
        const [x, y, nx, ny] = at(car.s);
        const [px, py] = [x + nx * car.off, y + ny * car.off];
        const d = Math.hypot(px - pointer.x, py - pointer.y);
        let push = 0;
        if (d < REACH) {
          const side = (px - pointer.x) * nx + (py - pointer.y) * ny >= 0 ? 1 : -1;
          push = side * (1 - d / REACH) * 2400;
          car.flag = 1.5; // seconds of yellow after the last nudge
        }
        // a damped spring pulls the car back to the racing line
        car.offV += (push - 60 * car.off - 9 * car.offV) * dt;
        car.off = Math.max(-REACH, Math.min(REACH, car.off + car.offV * dt));
        car.flag = Math.max(0, car.flag - dt);
        car.trail.push([px, py]);
        if (car.trail.length > 14) car.trail.shift();
      }
    }

    function draw() {
      const { width, height } = canvas!.getBoundingClientRect();
      ctx!.clearRect(0, 0, width, height);
      ctx!.lineJoin = ctx!.lineCap = "round";
      ctx!.strokeStyle = trackColour;
      ctx!.lineWidth = 14;
      ctx!.beginPath();
      pts.forEach(([x, y], i) => (i ? ctx!.lineTo(x, y) : ctx!.moveTo(x, y)));
      ctx!.stroke();
      for (const car of cars) {
        const c = car.flag > 0 ? flagColour : car.color;
        ctx!.strokeStyle = c;
        ctx!.lineWidth = 3;
        ctx!.globalAlpha = 0.35;
        ctx!.beginPath();
        car.trail.forEach(([x, y], i) => (i ? ctx!.lineTo(x, y) : ctx!.moveTo(x, y)));
        ctx!.stroke();
        ctx!.globalAlpha = 1;
        const [x, y] = car.trail[car.trail.length - 1] ?? at(car.s);
        ctx!.fillStyle = c;
        ctx!.shadowColor = c;
        ctx!.shadowBlur = 10;
        ctx!.beginPath();
        ctx!.arc(x, y, 4.5, 0, Math.PI * 2);
        ctx!.fill();
        ctx!.shadowBlur = 0;
      }
    }

    fit();
    const still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    let frame = 0;
    let last = performance.now();
    function loop(now: number) {
      step(Math.min(0.05, (now - last) / 1000)); // cap the step after a background tab
      last = now;
      draw();
      frame = requestAnimationFrame(loop);
    }
    if (still) draw();
    else frame = requestAnimationFrame(loop);

    const move = (e: PointerEvent) => {
      const r = canvas.getBoundingClientRect();
      [pointer.x, pointer.y] = [e.clientX - r.left, e.clientY - r.top];
    };
    const leave = () => ([pointer.x, pointer.y] = [-1e4, -1e4]);
    const resize = new ResizeObserver(() => { fit(); if (still) draw(); });
    resize.observe(canvas);
    canvas.addEventListener("pointermove", move);
    canvas.addEventListener("pointerleave", leave);
    return () => {
      cancelAnimationFrame(frame);
      resize.disconnect();
      canvas.removeEventListener("pointermove", move);
      canvas.removeEventListener("pointerleave", leave);
    };
  }, []);

  return <canvas ref={ref} className={className} aria-hidden />;
}
