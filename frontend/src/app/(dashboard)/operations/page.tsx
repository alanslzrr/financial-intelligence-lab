"use client"

import * as React from "react"
import { PlusIcon, ArrowLeftRight } from "lucide-react"

import { usePortfolios } from "@/hooks/use-portfolios"
import { useOperations, useOperationStats } from "@/hooks/use-operations"
import { OperationStatsDisplay } from "@/components/operations/operation-stats"
import { OperationForm } from "@/components/operations/operation-form"
import { OperationsFilters } from "@/components/operations/operations-filters"
import { OperationsTable } from "@/components/operations/operations-table"
import { PageHeader } from "@/components/shared/page-header"
import { EmptyState } from "@/components/shared/empty-state"
import { ErrorAlert } from "@/components/shared/error-alert"
import { PortfolioSelector } from "@/components/shared/portfolio-selector"
import { Button } from "@/components/ui/button"
import { Skeleton } from "@/components/ui/skeleton"
import type { OperationFilter } from "@/types"

type FilterState = Omit<OperationFilter, "portfolio_id" | "skip" | "limit">

export default function OperationsPage() {
  const { data: portfolios, isLoading: portfoliosLoading } = usePortfolios()

  const [selectedPortfolioId, setSelectedPortfolioId] = React.useState("")
  const [formOpen, setFormOpen] = React.useState(false)
  const [filters, setFilters] = React.useState<FilterState>({})

  // Auto-select first portfolio once loaded
  React.useEffect(() => {
    if (portfolios && portfolios.length > 0 && !selectedPortfolioId) {
      setSelectedPortfolioId(portfolios[0].id)
    }
  }, [portfolios, selectedPortfolioId])

  const fullFilters: OperationFilter = {
    portfolio_id: selectedPortfolioId,
    ...filters,
  }

  const {
    data: operations,
    isLoading: operationsLoading,
    error: operationsError,
  } = useOperations(fullFilters)

  const { data: stats, isLoading: statsLoading } =
    useOperationStats(selectedPortfolioId)

  if (portfoliosLoading) {
    return (
      <div className="flex flex-col gap-6">
        <div className="flex flex-col gap-2">
          <Skeleton className="h-6 w-40" />
          <Skeleton className="h-4 w-64" />
        </div>
        <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-6">
          {Array.from({ length: 6 }).map((_, i) => (
            <Skeleton key={i} className="h-24 w-full rounded-xl" />
          ))}
        </div>
        <Skeleton className="h-64 w-full rounded-xl" />
      </div>
    )
  }

  if (!portfolios || portfolios.length === 0) {
    return (
      <div className="flex flex-col gap-6">
        <PageHeader
          title="Operations"
          description="Record and review your buy and sell transactions."
        />
        <EmptyState
          icon={ArrowLeftRight}
          title="No portfolios yet"
          description="Create a portfolio first before recording operations."
        />
      </div>
    )
  }

  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        title="Operations"
        description="Record and review your buy and sell transactions."
      >
        <Button size="sm" onClick={() => setFormOpen(true)}>
          <PlusIcon data-icon="inline-start" />
          New Operation
        </Button>
      </PageHeader>

      {/* Portfolio selector */}
      <div className="flex items-center gap-3">
        <span className="text-sm text-muted-foreground">Portfolio:</span>
        <PortfolioSelector
          portfolios={portfolios}
          value={selectedPortfolioId}
          onChange={(id) => {
            setSelectedPortfolioId(id)
            setFilters({})
          }}
        />
      </div>

      {/* Stats */}
      {statsLoading ? (
        <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-6">
          {Array.from({ length: 6 }).map((_, i) => (
            <Skeleton key={i} className="h-24 w-full rounded-xl" />
          ))}
        </div>
      ) : stats ? (
        <OperationStatsDisplay stats={stats} />
      ) : null}

      {/* Filters */}
      <OperationsFilters filters={filters} onFiltersChange={setFilters} />

      {/* Operations table */}
      {operationsLoading ? (
        <Skeleton className="h-64 w-full rounded-xl" />
      ) : operationsError ? (
        <ErrorAlert
          message={
            operationsError instanceof Error
              ? operationsError.message
              : "Failed to load operations."
          }
        />
      ) : (
        <OperationsTable operations={operations ?? []} />
      )}

      {/* Form dialog */}
      <OperationForm
        open={formOpen}
        onOpenChange={setFormOpen}
        portfolios={portfolios}
        defaultPortfolioId={selectedPortfolioId}
      />
    </div>
  )
}
