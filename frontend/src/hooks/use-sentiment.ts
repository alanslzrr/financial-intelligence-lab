import { useMutation } from "@tanstack/react-query"
import { apiClient } from "@/lib/api-client"
import type { SentimentResponse } from "@/types"

export function useSentiment() {
  return useMutation<SentimentResponse, Error, string>({
    mutationFn: (symbol: string) =>
      apiClient.get<SentimentResponse>(`/api/v1/sentiment/${symbol}`),
  })
}
