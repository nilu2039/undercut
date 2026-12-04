import { useQuery } from "@tanstack/react-query";
import type { z } from "zod";
import { getByRef } from "@/lib/api";

/** A decision's chart or replay data (`/race-positions`, `/replay`); null when it has none. */
export function useByRef<T>(path: string, ref: string, schema: z.ZodType<T>) {
  return useQuery({ queryKey: [path, ref], queryFn: () => getByRef(path, ref, schema), staleTime: Infinity, retry: 1 });
}
