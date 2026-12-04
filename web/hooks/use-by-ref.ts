import { useQuery } from "@tanstack/react-query";
import type { z } from "zod";
import { getByRef } from "@/lib/api";

/** A decision's chart or replay data (`/race-positions`, `/replay`); null when it has none. No ref, no request. */
export function useByRef<T>(path: string, ref: string | undefined, schema: z.ZodType<T>) {
  return useQuery({
    queryKey: [path, ref],
    queryFn: () => getByRef(path, ref ?? "", schema),
    enabled: Boolean(ref),
    staleTime: Infinity,
    retry: 1,
  });
}
