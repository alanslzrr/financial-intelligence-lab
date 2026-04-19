import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { apiClient } from "@/lib/api-client"
import type {
  AskOpportunityRequest,
  Opportunity,
  OpportunityQuestion,
  ScoutRequest,
  ScoutRun,
  UniverseMeta,
} from "@/types"

// metadata used by the setup panel (sector list, research universe size)
export function useUniverseMeta() {
  return useQuery<UniverseMeta>({
    queryKey: ["opportunities", "meta"],
    queryFn: () => apiClient.get<UniverseMeta>("/api/v1/opportunities/meta/universe"),
    staleTime: 5 * 60_000,
  })
}

// the main "run scout" mutation. returns the full run payload.
export function useRunOpportunityScout() {
  const queryClient = useQueryClient()
  return useMutation<ScoutRun, Error, ScoutRequest>({
    mutationFn: (body) =>
      apiClient.post<ScoutRun>("/api/v1/opportunities/scout", body),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["opportunities", "history"] })
    },
  })
}

export function useScoutHistory(limit = 10) {
  return useQuery<ScoutRun[]>({
    queryKey: ["opportunities", "history", limit],
    queryFn: () =>
      apiClient.get<ScoutRun[]>("/api/v1/opportunities/scout", {
        params: { limit },
      }),
    staleTime: 30_000,
  })
}

export function useScoutRun(runId: string | null) {
  return useQuery<ScoutRun>({
    queryKey: ["opportunities", "run", runId],
    queryFn: () =>
      apiClient.get<ScoutRun>(`/api/v1/opportunities/scout/${runId}`),
    enabled: Boolean(runId),
  })
}

export function useOpportunity(opportunityId: string | null) {
  return useQuery<Opportunity>({
    queryKey: ["opportunities", "item", opportunityId],
    queryFn: () =>
      apiClient.get<Opportunity>(`/api/v1/opportunities/${opportunityId}`),
    enabled: Boolean(opportunityId),
  })
}

export function useOpportunityQuestions(opportunityId: string | null) {
  return useQuery<OpportunityQuestion[]>({
    queryKey: ["opportunities", "questions", opportunityId],
    queryFn: () =>
      apiClient.get<OpportunityQuestion[]>(
        `/api/v1/opportunities/${opportunityId}/questions`
      ),
    enabled: Boolean(opportunityId),
    staleTime: 0,
  })
}

export function useAskOpportunityQuestion(opportunityId: string | null) {
  const queryClient = useQueryClient()
  return useMutation<OpportunityQuestion, Error, AskOpportunityRequest>({
    mutationFn: (body) => {
      if (!opportunityId) {
        return Promise.reject(new Error("opportunity is not selected"))
      }
      return apiClient.post<OpportunityQuestion>(
        `/api/v1/opportunities/${opportunityId}/questions`,
        body
      )
    },
    onSuccess: () => {
      queryClient.invalidateQueries({
        queryKey: ["opportunities", "questions", opportunityId],
      })
    },
  })
}
