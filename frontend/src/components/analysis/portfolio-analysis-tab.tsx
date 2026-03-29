"use client"

import * as React from "react"
import { toast } from "sonner"
import { useGeneratePortfolioAnalysis, useAnalysisHistory } from "@/hooks/use-analysis"
import { usePortfolios } from "@/hooks/use-portfolios"
import { Button } from "@/components/ui/button"
import { Label } from "@/components/ui/label"
import { Checkbox } from "@/components/ui/checkbox"
import { PortfolioSelector } from "@/components/shared/portfolio-selector"
import { AnalysisResult } from "@/components/analysis/analysis-result"
import { AnalysisHistory } from "@/components/analysis/analysis-history"
import { ErrorAlert } from "@/components/shared/error-alert"
import { EmptyState } from "@/components/shared/empty-state"
import { Skeleton } from "@/components/ui/skeleton"
import { Briefcase } from "lucide-react"

export function PortfolioAnalysisTab() {
  const [portfolioId, setPortfolioId] = React.useState("")
  const [forceRegenerate, setForceRegenerate] = React.useState(false)

  const { data: portfolios, isLoading: portfoliosLoading } = usePortfolios()

  const {
    mutate: generateAnalysis,
    data: analysisResult,
    isPending,
    error: mutationError,
    reset,
  } = useGeneratePortfolioAnalysis()

  const {
    data: history,
    isLoading: historyLoading,
    refetch: refetchHistory,
  } = useAnalysisHistory({ analysis_type: "PORTFOLIO" })

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    if (!portfolioId) return

    reset()
    generateAnalysis(
      { id: portfolioId, force_regenerate: forceRegenerate },
      {
        onSuccess: () => {
          toast.success("Portfolio analysis generated")
          refetchHistory()
        },
        onError: (err) => {
          toast.error(err.message)
        },
      }
    )
  }

  if (portfoliosLoading) {
    return (
      <div className="flex flex-col gap-4">
        <Skeleton className="h-8 w-48 rounded-lg" />
        <Skeleton className="h-8 w-32 rounded-lg" />
      </div>
    )
  }

  if (!portfolios || portfolios.length === 0) {
    return (
      <EmptyState
        icon={Briefcase}
        title="No portfolios found"
        description="Create a portfolio first to run portfolio-level analysis."
      />
    )
  }

  return (
    <div className="flex flex-col gap-6">
      <form onSubmit={handleSubmit} className="flex flex-col gap-4">
        <div className="flex flex-col gap-1.5">
          <Label>Portfolio</Label>
          <div className="flex items-center gap-2">
            <PortfolioSelector
              portfolios={portfolios}
              value={portfolioId}
              onChange={setPortfolioId}
            />
            <Button type="submit" disabled={isPending || !portfolioId}>
              {isPending ? "Generating…" : "Generate"}
            </Button>
          </div>
        </div>

        <div className="flex items-center gap-2">
          <Checkbox
            id="force-regen-portfolio"
            checked={forceRegenerate}
            onCheckedChange={(checked) =>
              setForceRegenerate(checked === true)
            }
          />
          <Label
            htmlFor="force-regen-portfolio"
            className="text-sm text-muted-foreground cursor-pointer"
          >
            Force regenerate (bypass cache)
          </Label>
        </div>
      </form>

      {mutationError && <ErrorAlert message={mutationError.message} />}

      {isPending && <Skeleton className="h-40 w-full rounded-xl" />}

      {analysisResult && !isPending && (
        <AnalysisResult analysis={analysisResult} />
      )}

      <div className="flex flex-col gap-3">
        <h3 className="text-sm font-medium text-muted-foreground">
          Analysis History
        </h3>
        {historyLoading && (
          <div className="flex flex-col gap-2">
            {Array.from({ length: 3 }).map((_, i) => (
              <Skeleton key={i} className="h-10 w-full rounded-lg" />
            ))}
          </div>
        )}
        {!historyLoading && history && (
          <AnalysisHistory analyses={history} />
        )}
      </div>
    </div>
  )
}
