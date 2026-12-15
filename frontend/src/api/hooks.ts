import {
  keepPreviousData,
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";
import {
  api,
  send,
  unwrap,
  type ImpressionsOut,
  type SimulationIn,
  type SimulationOut,
} from "./client";
import type { BusinessSpec, Options, Report, WorldPreview } from "./types";

const ACTIVE = new Set(["queued", "running"]);
const POLL_MS = 1500;

export function useOptions() {
  return useQuery({
    queryKey: ["options"],
    queryFn: async () =>
      (await unwrap(api.GET("/api/v1/options"))) as unknown as Options,
    staleTime: Infinity,
  });
}

export function useBusinesses(scope: "mine" | "all" = "mine") {
  return useQuery({
    queryKey: ["businesses", scope],
    queryFn: () =>
      unwrap(
        api.GET("/api/v1/businesses", {
          params: { query: { limit: 100, scope } },
        }),
      ),
  });
}

export function useBusiness(id: string | undefined) {
  return useQuery({
    queryKey: ["business", id],
    enabled: !!id,
    queryFn: () =>
      unwrap(
        api.GET("/api/v1/businesses/{business_id}", {
          params: { path: { business_id: id! } },
        }),
      ),
  });
}

export function useWorld(id: string | undefined) {
  return useQuery({
    queryKey: ["world", id],
    enabled: !!id,
    staleTime: Infinity,
    queryFn: async () =>
      (await unwrap(
        api.GET("/api/v1/businesses/{business_id}/world", {
          params: { path: { business_id: id! } },
        }),
      )) as unknown as WorldPreview,
  });
}

export function useSimulations(businessId: string | undefined) {
  return useQuery({
    queryKey: ["simulations", businessId],
    enabled: !!businessId,
    queryFn: () =>
      unwrap(
        api.GET("/api/v1/businesses/{business_id}/simulations", {
          params: { path: { business_id: businessId! }, query: { limit: 50 } },
        }),
      ),
    refetchInterval: (q) =>
      q.state.data?.items.some((s) => ACTIVE.has(s.status)) ? POLL_MS : false,
  });
}

export function useImpressionRuns(businessId: string | undefined) {
  return useQuery({
    queryKey: ["impressions", businessId],
    enabled: !!businessId,
    queryFn: () =>
      unwrap(
        api.GET("/api/v1/businesses/{business_id}/impressions", {
          params: { path: { business_id: businessId! }, query: { limit: 10 } },
        }),
      ),
    refetchInterval: (q) =>
      q.state.data?.items.some((s) => ACTIVE.has(s.status)) ? POLL_MS : false,
  });
}

/** A simulation, polled while it is queued or running. */
export function useSimulation(id: string | undefined) {
  return useQuery({
    queryKey: ["simulation", id],
    enabled: !!id,
    queryFn: () =>
      unwrap(
        api.GET("/api/v1/simulations/{simulation_id}", {
          params: { path: { simulation_id: id! } },
        }),
      ),
    refetchInterval: (q) =>
      q.state.data && ACTIVE.has(q.state.data.status) ? POLL_MS : false,
  });
}

export function useReport(sim: SimulationOut | undefined) {
  return useQuery({
    queryKey: ["report", sim?.id],
    enabled: sim?.status === "finished",
    staleTime: Infinity,
    queryFn: async () =>
      (await unwrap(
        api.GET("/api/v1/simulations/{simulation_id}/report", {
          params: { path: { simulation_id: sim!.id } },
        }),
      )) as unknown as Report,
  });
}

export function usePeople(
  sim: SimulationOut | undefined,
  version: string | undefined,
) {
  return useQuery({
    queryKey: ["people", sim?.id, version],
    enabled: sim?.status === "finished" && !!version,
    staleTime: Infinity,
    queryFn: () =>
      unwrap(
        api.GET("/api/v1/simulations/{simulation_id}/people", {
          params: { path: { simulation_id: sim!.id }, query: { version } },
        }),
      ),
  });
}

export function useAgent(agentId: number | undefined) {
  return useQuery({
    queryKey: ["agent", agentId],
    enabled: agentId !== undefined,
    staleTime: Infinity,
    queryFn: () =>
      unwrap(
        api.GET("/api/v1/agents/{agent_id}", {
          params: { path: { agent_id: agentId! } },
        }),
      ),
  });
}

export function useCreateBusiness() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (spec: BusinessSpec) =>
      send(() =>
        api.POST("/api/v1/businesses", {
          body: spec as unknown as Record<string, never>,
        }),
      ),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["businesses"] }),
  });
}

export function useStartSimulation(businessId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: SimulationIn) =>
      send(() =>
        api.POST("/api/v1/businesses/{business_id}/simulations", {
          params: { path: { business_id: businessId } },
          body,
        }),
      ),
    onSuccess: (sim) => {
      qc.setQueryData(["simulation", sim.id], sim);
      qc.invalidateQueries({ queryKey: ["simulations", businessId] });
      qc.invalidateQueries({ queryKey: ["me"] });
    },
  });
}

export function useStartImpressions(businessId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (sample: number): Promise<ImpressionsOut> =>
      send(() =>
        api.POST("/api/v1/businesses/{business_id}/impressions", {
          params: { path: { business_id: businessId } },
          body: { sample, quotes: true, seed: 0 },
        }),
      ),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["impressions", businessId] });
      qc.invalidateQueries({ queryKey: ["me"] });
    },
  });
}

/** NSW suburbs whose name matches the text (at least 2 letters). */
/** Suburbs whose names contain the text. With a region, only that region's suburbs; with a region
 * and no text (browse), its biggest suburbs. */
export function useSuburbSearch(text: string, region?: string, browse = false) {
  const q = text.trim();
  const browsing = q.length < 2;
  return useQuery({
    queryKey: [
      "suburbs",
      "search",
      region ?? "",
      browsing ? "" : q.toLowerCase(),
    ],
    enabled: browsing ? browse && !!region : true,
    staleTime: Infinity,
    placeholderData: keepPreviousData,
    queryFn: () =>
      unwrap(
        api.GET("/api/v1/suburbs", {
          params: {
            query: {
              q: browsing ? "" : q,
              limit: browsing ? 50 : 12,
              ...(region ? { region } : {}),
            },
          },
        }),
      ),
  });
}

/** Names and populations for suburb codes, in the order given. */
export function useSuburbsByCode(codes: string[] | null | undefined) {
  const list = codes ?? [];
  return useQuery({
    queryKey: ["suburbs", "codes", list.join(",")],
    enabled: list.length > 0,
    staleTime: Infinity,
    queryFn: () =>
      unwrap(
        api.GET("/api/v1/suburbs", {
          params: { query: { codes: list.join(",") } },
        }),
      ),
  });
}
