import { useMutation, useQuery } from "@tanstack/react-query"
import { apiClient } from "@/lib/api-client"
import type { AnalysisResponse } from "@/types"

interface GenerateAssetAnalysisParams {
  symbol: string
  force_regenerate?: boolean
}

interface GeneratePortfolioAnalysisParams {
  id: string
  force_regenerate?: boolean
}

interface AnalysisHistoryParams {
  analysis_type?: "ASSET" | "PORTFOLIO"
  asset_symbol?: string
  portfolio_id?: string
  limit?: number
  offset?: number
}

export function useGenerateAssetAnalysis() {
  return useMutation<AnalysisResponse, Error, GenerateAssetAnalysisParams>({
    mutationFn: ({ symbol, force_regenerate = false }) =>
      apiClient.post<AnalysisResponse>(
        `/api/v1/analysis/asset/${symbol}`,
        undefined,
        { params: { force_regenerate } }
      ),
  })
}

export function useGeneratePortfolioAnalysis() {
  return useMutation<
    AnalysisResponse,
    Error,
    GeneratePortfolioAnalysisParams
  >({
    mutationFn: ({ id, force_regenerate = false }) =>
      apiClient.post<AnalysisResponse>(
        `/api/v1/analysis/portfolio/${id}`,
        undefined,
        { params: { force_regenerate } }
      ),
  })
}

export function useAnalysisHistory(params: AnalysisHistoryParams = {}) {
  return useQuery<AnalysisResponse[]>({
    queryKey: ["analysis", "history", params],
    queryFn: () =>
      apiClient.get<AnalysisResponse[]>("/api/v1/analysis/history", {
        params: params as Record<string, string | number | boolean | undefined | null>,
      }),
    staleTime: 30_000,
  })
}
