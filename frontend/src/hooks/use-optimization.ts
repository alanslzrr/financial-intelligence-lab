import { useMutation } from "@tanstack/react-query"
import { apiClient } from "@/lib/api-client"
import type { OptimizationRequest, OptimizationResponse } from "@/types"

export function useOptimization() {
  return useMutation<OptimizationResponse, Error, OptimizationRequest>({
    mutationFn: ({ portfolio_id, ...body }) =>
      apiClient.post<OptimizationResponse>(
        `/api/v1/prediction/optimization/${portfolio_id}`,
        body
      ),
  })
}
