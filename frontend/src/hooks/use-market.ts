import { useQuery } from "@tanstack/react-query"
import { apiClient } from "@/lib/api-client"
import type {
  AssetSearchResult,
  AssetInfo,
  CurrentPriceResponse,
  HistoricalPriceResponse,
} from "@/types"

export function useAssetSearch(query: string, limit = 10) {
  return useQuery<AssetSearchResult[]>({
    queryKey: ["market", "assets", "search", query, limit],
    queryFn: () =>
      apiClient.get<AssetSearchResult[]>("/api/v1/market/assets/search", {
        params: { q: query, limit },
      }),
    enabled: query.length >= 2,
    staleTime: 60_000,
  })
}

export function useAssetInfo(symbol: string) {
  return useQuery<AssetInfo>({
    queryKey: ["market", "assets", symbol],
    queryFn: () =>
      apiClient.get<AssetInfo>(`/api/v1/market/assets/${symbol}`),
    enabled: Boolean(symbol),
    staleTime: 5 * 60_000,
  })
}

export function useCurrentPrice(symbol: string) {
  return useQuery<CurrentPriceResponse>({
    queryKey: ["market", "prices", symbol, "current"],
    queryFn: () =>
      apiClient.get<CurrentPriceResponse>(
        `/api/v1/market/prices/${symbol}/current`
      ),
    enabled: Boolean(symbol),
    staleTime: 30_000,
    refetchInterval: 60_000,
  })
}

export function useHistoricalPrices(symbol: string, days: number) {
  return useQuery<HistoricalPriceResponse>({
    queryKey: ["market", "prices", symbol, "historical", days],
    queryFn: () =>
      apiClient.get<HistoricalPriceResponse>(
        `/api/v1/market/prices/${symbol}/historical`,
        { params: { days } }
      ),
    enabled: Boolean(symbol),
    staleTime: 5 * 60_000,
  })
}
