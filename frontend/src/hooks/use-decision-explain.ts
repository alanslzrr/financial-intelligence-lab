import { useMutation } from "@tanstack/react-query"
import { apiClient } from "@/lib/api-client"
import type { DecisionExplainResponse, RebalancingRequest } from "@/types"

export function useDecisionExplain() {
  return useMutation<DecisionExplainResponse, Error, RebalancingRequest>({
    mutationFn: ({ portfolio_id, ...body }) =>
      apiClient.post<DecisionExplainResponse>(
        `/api/v1/rebalancing/${portfolio_id}/explain`,
        body
      ),
  })
}
