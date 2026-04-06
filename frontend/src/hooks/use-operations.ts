"use client"

import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query"
import { apiClient } from "@/lib/api-client"
import { toISODateTime } from "@/lib/formatters"
import type {
  OperationCreate,
  OperationFilter,
  OperationResponse,
  OperationStats,
} from "@/types"

// ---------------------------------------------------------------------------
// Query keys
// ---------------------------------------------------------------------------

export const operationKeys = {
  all: ["operations"] as const,
  lists: () => [...operationKeys.all, "list"] as const,
  list: (filters: OperationFilter) =>
    [...operationKeys.lists(), filters] as const,
  stats: (portfolioId: string) =>
    [...operationKeys.all, "stats", portfolioId] as const,
}

// ---------------------------------------------------------------------------
// Hooks
// ---------------------------------------------------------------------------

export function useOperations(filters: OperationFilter) {
  return useQuery({
    queryKey: operationKeys.list(filters),
    queryFn: () =>
      apiClient.get<OperationResponse[]>("/api/v1/operations/", {
        params: {
          portfolio_id: filters.portfolio_id,
          asset_symbol: filters.asset_symbol,
          operation_type: filters.operation_type,
          date_from: filters.date_from ? toISODateTime(filters.date_from) : undefined,
          date_to: filters.date_to ? toISODateTime(filters.date_to) : undefined,
          skip: filters.skip,
          limit: filters.limit,
        },
      }),
    enabled: Boolean(filters.portfolio_id),
  })
}

export function useCreateOperation() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: (data: OperationCreate) =>
      apiClient.post<OperationResponse>("/api/v1/operations/", {
        ...data,
        operation_date: toISODateTime(data.operation_date),
      }),
    onSuccess: (_data, variables) => {
      queryClient.invalidateQueries({ queryKey: operationKeys.lists() })
      queryClient.invalidateQueries({
        queryKey: operationKeys.stats(variables.portfolio_id),
      })
    },
  })
}

export function useOperationStats(portfolioId: string) {
  return useQuery({
    queryKey: operationKeys.stats(portfolioId),
    queryFn: () =>
      apiClient.get<OperationStats>(`/api/v1/operations/stats/${portfolioId}`),
    enabled: Boolean(portfolioId),
  })
}
