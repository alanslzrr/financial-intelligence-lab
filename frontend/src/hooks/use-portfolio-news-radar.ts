"use client"

import { useQuery } from "@tanstack/react-query"
import { apiClient } from "@/lib/api-client"
import type { PortfolioNewsRadarResponse } from "@/types"

export const newsRadarKeys = {
  all: ["portfolios", "news-radar"] as const,
  detail: (id: string) => [...newsRadarKeys.all, id] as const,
}

export function usePortfolioNewsRadar(portfolioId: string) {
  return useQuery({
    queryKey: newsRadarKeys.detail(portfolioId),
    queryFn: () =>
      apiClient.get<PortfolioNewsRadarResponse>(
        `/api/v1/portfolios/${portfolioId}/news-radar`
      ),
    enabled: Boolean(portfolioId),
    // the radar is "live-ish" — refetching every visit would be wasteful and
    // bombard the news provider, but stale data older than 5 min is unhelpful
    staleTime: 5 * 60_000,
  })
}
