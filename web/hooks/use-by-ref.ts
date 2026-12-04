import { useQuery } from "@tanstack/react-query";
import { getByRef } from "@/lib/api";

/** A decision's chart or replay data (`/race-positions`, `/replay`); null when it has none. */
export function useByRef<T>(path: string, ref: string) {
  return useQuery({ queryKey: [path, ref], queryFn: () => getByRef<T>(path, ref), staleTime: Infinity, retry: 1 });
}
