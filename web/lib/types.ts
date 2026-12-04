/** Response shapes of the undercut API (docs/api/). */

export type CitedDecision = { ref: string; title: string | null; url: string | null };

export type AskResponse = {
  question: string;
  answer: string;
  cited_decisions: CitedDecision[];
  cited_articles: string[];
  cached: boolean;
};

export type RacePositions = {
  ref: string;
  event: string;
  laps: number;
  incident_lap: number | null;
  cars: { car_number: number; driver_code: string; involved: boolean; positions: number[] }[];
};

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
