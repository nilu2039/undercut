import { z } from "zod";

/** The undercut API's response shapes (docs/api/), checked at runtime; types are inferred from them. */

export const citedDecisionSchema = z.object({ ref: z.string(), title: z.string().nullable(), url: z.string().nullable() });

export const askResponseSchema = z.object({
  question: z.string(),
  answer: z.string(),
  cited_decisions: z.array(citedDecisionSchema),
  cited_articles: z.array(z.string()),
  cached: z.boolean(),
});

export const racePositionsSchema = z.object({
  ref: z.string(),
  event: z.string(),
  laps: z.number(),
  incident_lap: z.number().nullable(),
  cars: z.array(
    z.object({ car_number: z.number(), driver_code: z.string(), involved: z.boolean(), positions: z.array(z.number()) }),
  ),
});

export const replaySchema = z.object({
  ref: z.string(),
  at: z.string(),
  message: z.string(),
  turn: z.number().nullable(),
  lap: z.number().nullable(),
  timing: z.enum(["race_control", "closest_approach", "minute"]),
  track: z.array(z.array(z.number())),
  cars: z.array(
    z.object({
      car_number: z.number(),
      driver_code: z.string(),
      pos: z.object({ t: z.array(z.number()), x: z.array(z.number()), y: z.array(z.number()) }),
      tel: z.object({
        t: z.array(z.number()),
        speed: z.array(z.number()),
        throttle: z.array(z.number()),
        brake: z.array(z.number()),
        gear: z.array(z.number()),
      }),
    }),
  ),
});

/** Error bodies of 429/503 (`{"detail": "..."}`); 422's detail is a list and 500s are plain text. */
export const errorBodySchema = z.object({ detail: z.string().min(1) });

/** Same limits as the API's AskRequest. */
export const questionSchema = z.string().trim().min(3).max(500);

export type CitedDecision = z.infer<typeof citedDecisionSchema>;
export type AskResponse = z.infer<typeof askResponseSchema>;
export type RacePositions = z.infer<typeof racePositionsSchema>;
export type Replay = z.infer<typeof replaySchema>;
