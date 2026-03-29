import { useMutation } from "@tanstack/react-query"
import { apiClient } from "@/lib/api-client"
import type { RebalancingRequest, RebalancingResponse } from "@/types"

export function useRebalancing() {
  return useMutation<RebalancingResponse, Error, RebalancingRequest>({
    mutationFn: ({ portfolio_id, ...body }) =>
      apiClient.post<RebalancingResponse>(
        `/api/v1/rebalancing/${portfolio_id}`,
        body
      ),
  })
}
