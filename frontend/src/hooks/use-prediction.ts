import { useMutation } from "@tanstack/react-query"
import { apiClient } from "@/lib/api-client"
import type { PredictionRequest, PredictionResponse } from "@/types"

export function usePrediction() {
  return useMutation<PredictionResponse, Error, PredictionRequest>({
    mutationFn: ({ symbol, horizon_days, model_type }) =>
      apiClient.post<PredictionResponse>(`/api/v1/prediction/${symbol}`, {
        horizon_days,
        model_type,
      }),
  })
}
