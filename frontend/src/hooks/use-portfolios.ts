"use client"

import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query"
import { apiClient } from "@/lib/api-client"
import type {
  PortfolioCreate,
  PortfolioResponse,
  PortfolioDetailResponse,
} from "@/types"

// ---------------------------------------------------------------------------
// Query keys
// ---------------------------------------------------------------------------

export const portfolioKeys = {
  all: ["portfolios"] as const,
  lists: () => [...portfolioKeys.all, "list"] as const,
  detail: (id: string) => [...portfolioKeys.all, "detail", id] as const,
}

// ---------------------------------------------------------------------------
// Hooks
// ---------------------------------------------------------------------------

export function usePortfolios() {
  return useQuery({
    queryKey: portfolioKeys.lists(),
    queryFn: () => apiClient.get<PortfolioResponse[]>("/api/v1/portfolios/"),
  })
}

export function usePortfolio(id: string) {
  return useQuery({
    queryKey: portfolioKeys.detail(id),
    queryFn: () =>
      apiClient.get<PortfolioDetailResponse>(`/api/v1/portfolios/${id}`),
    enabled: Boolean(id),
  })
}

export function useCreatePortfolio() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: (data: PortfolioCreate) =>
      apiClient.post<PortfolioResponse>("/api/v1/portfolios/", data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: portfolioKeys.lists() })
    },
  })
}

export function useDeletePortfolio() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: (id: string) =>
      apiClient.del<void>(`/api/v1/portfolios/${id}`),
    onSuccess: (_data, id) => {
      queryClient.invalidateQueries({ queryKey: portfolioKeys.lists() })
      queryClient.removeQueries({ queryKey: portfolioKeys.detail(id) })
    },
  })
}
