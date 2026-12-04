"use client";

import { useState } from "react";

export type RacePositions = {
  ref: string;
  event: string;
  laps: number;
  incident_lap: number | null;
  cars: { car_number: number; driver_code: string; involved: boolean; positions: number[] }[];
};

// first three categorical slots: the only ones that stay distinct for every pair and colour-vision type
const SERIES = ["var(--series-1)", "var(--series-2)", "var(--series-3)"];
const W = 640;
const PAD = { top: 12, right: 44, bottom: 28, left: 28 };

/** Bump chart: every car's position each lap, the decision's cars highlighted, the incident lap marked. */
export function RaceChart({ data }: { data: RacePositions }) {
  const [hover, setHover] = useState<number | null>(null);
  const rows = Math.max(...data.cars.flatMap((c) => c.positions));
  const H = PAD.top + PAD.bottom + rows * 14;
  const x = (lap: number) => PAD.left + ((lap - 1) / Math.max(data.laps - 1, 1)) * (W - PAD.left - PAD.right);
  const y = (pos: number) => PAD.top + ((pos - 1) / Math.max(rows - 1, 1)) * (H - PAD.top - PAD.bottom);
  const path = (ps: number[]) => ps.map((p, i) => `${i ? "L" : "M"}${x(i + 1).toFixed(1)},${y(p).toFixed(1)}`).join("");
  const focus = data.cars.filter((c) => c.involved).slice(0, SERIES.length);
  const context = data.cars.filter((c) => !focus.includes(c));
  const ticks = Array.from({ length: data.laps }, (_, i) => i + 1).filter((l) => l === 1 || l % 10 === 0);

  function onMove(e: React.PointerEvent<SVGSVGElement>) {
    const box = e.currentTarget.getBoundingClientRect();
    const px = ((e.clientX - box.left) / box.width) * W;
    const lap = Math.round(1 + ((px - PAD.left) / (W - PAD.left - PAD.right)) * (data.laps - 1));
    setHover(Math.min(Math.max(lap, 1), data.laps));
  }

  return (
    <figure className="race-chart">
      <figcaption>
        Race positions, {data.event}
        {data.incident_lap && <> · incident on lap {data.incident_lap}</>}
      </figcaption>
      {focus.length > 0 && (
        <ul className="legend" aria-label="Highlighted cars">
          {focus.map((c, i) => (
            <li key={c.car_number}>
              <span className="swatch" style={{ background: SERIES[i] }} />
              {c.driver_code} (car {c.car_number})
            </li>
          ))}
          <li><span className="swatch" style={{ background: "var(--context)" }} />other cars</li>
        </ul>
      )}
      <div className="plot">
        <svg
          viewBox={`0 0 ${W} ${H}`}
          role="img"
          aria-label={`Lap-by-lap positions in the ${data.event}; table below`}
          onPointerMove={onMove}
          onPointerLeave={() => setHover(null)}
        >
          {data.incident_lap && (
            <rect
              className="incident"
              x={x(Math.max(data.incident_lap - 1, 1))}
              width={x(Math.min(data.incident_lap + 1, data.laps)) - x(Math.max(data.incident_lap - 1, 1))}
              y={PAD.top - 6}
              height={H - PAD.top - PAD.bottom + 12}
            />
          )}
          {[1, 5, 10, 15, 20].filter((p) => p <= rows).map((p) => (
            <text key={p} className="axis" x={PAD.left - 8} y={y(p) + 4} textAnchor="end">P{p}</text>
          ))}
          {ticks.map((l) => (
            <text key={l} className="axis" x={x(l)} y={H - 8} textAnchor="middle">{l === 1 ? "Lap 1" : l}</text>
          ))}
          {context.map((c) => (
            <path key={c.car_number} d={path(c.positions)} className="context-line" />
          ))}
          {focus.map((c, i) => {
            const last = c.positions.length;
            return (
              <g key={c.car_number}>
                <path d={path(c.positions)} className="focus-line" style={{ stroke: SERIES[i] }} />
                <text className="label" x={x(last) + 6} y={y(c.positions[last - 1]) + 4}>{c.driver_code}</text>
              </g>
            );
          })}
          {hover && (
            <g>
              <line className="crosshair" x1={x(hover)} x2={x(hover)} y1={PAD.top - 6} y2={H - PAD.bottom + 6} />
              {focus.map((c, i) =>
                c.positions[hover - 1] ? (
                  <circle key={c.car_number} cx={x(hover)} cy={y(c.positions[hover - 1])} r={4} className="dot" style={{ fill: SERIES[i] }} />
                ) : null,
              )}
            </g>
          )}
        </svg>
        {hover && (
          <div className="tooltip" style={{ left: `${(x(hover) / W) * 100}%` }} role="status">
            <strong>Lap {hover}</strong>
            {(focus.length ? focus : data.cars.slice(0, 3)).map((c) => (
              <div key={c.car_number}>
                {c.driver_code} {c.positions[hover - 1] ? `P${c.positions[hover - 1]}` : "out"}
              </div>
            ))}
          </div>
        )}
      </div>
      {focus.length > 0 && (
        <details>
          <summary>Table</summary>
          <table>
            <thead>
              <tr><th scope="col">Lap</th>{focus.map((c) => <th key={c.car_number} scope="col">{c.driver_code}</th>)}</tr>
            </thead>
            <tbody>
              {Array.from({ length: data.laps }, (_, i) => (
                <tr key={i} className={i + 1 === data.incident_lap ? "incident-row" : undefined}>
                  <th scope="row">{i + 1}</th>
                  {focus.map((c) => <td key={c.car_number}>{c.positions[i] ? `P${c.positions[i]}` : "–"}</td>)}
                </tr>
              ))}
            </tbody>
          </table>
        </details>
      )}
    </figure>
  );
}
