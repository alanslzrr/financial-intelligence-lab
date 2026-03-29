"use client"

import * as React from "react"
import { toast } from "sonner"
import { useGenerateAssetAnalysis, useAnalysisHistory } from "@/hooks/use-analysis"
import { Input } from "@/components/ui/input"
import { Button } from "@/components/ui/button"
import { Label } from "@/components/ui/label"
import { Checkbox } from "@/components/ui/checkbox"
import { AnalysisResult } from "@/components/analysis/analysis-result"
import { AnalysisHistory } from "@/components/analysis/analysis-history"
import { ErrorAlert } from "@/components/shared/error-alert"
import { Skeleton } from "@/components/ui/skeleton"

export function AssetAnalysisTab() {
  const [symbol, setSymbol] = React.useState("")
  const [forceRegenerate, setForceRegenerate] = React.useState(false)

  const {
    mutate: generateAnalysis,
    data: analysisResult,
    isPending,
    error: mutationError,
    reset,
  } = useGenerateAssetAnalysis()

  const {
    data: history,
    isLoading: historyLoading,
    refetch: refetchHistory,
  } = useAnalysisHistory({ analysis_type: "ASSET" })

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    const trimmed = symbol.trim().toUpperCase()
    if (!trimmed) return

    reset()
    generateAnalysis(
      { symbol: trimmed, force_regenerate: forceRegenerate },
      {
        onSuccess: () => {
          toast.success(`Analysis generated for ${trimmed}`)
          refetchHistory()
        },
        onError: (err) => {
          toast.error(err.message)
        },
      }
    )
  }

  return (
    <div className="flex flex-col gap-6">
      <form onSubmit={handleSubmit} className="flex flex-col gap-4">
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="asset-symbol">Asset Symbol</Label>
          <div className="flex items-center gap-2">
            <Input
              id="asset-symbol"
              placeholder="e.g. AAPL, BTC-USD"
              value={symbol}
              onChange={(e) => setSymbol(e.target.value)}
              className="max-w-xs font-mono"
              autoComplete="off"
            />
            <Button type="submit" disabled={isPending || !symbol.trim()}>
              {isPending ? "Generating…" : "Generate"}
            </Button>
          </div>
        </div>

        <div className="flex items-center gap-2">
          <Checkbox
            id="force-regen-asset"
            checked={forceRegenerate}
            onCheckedChange={(checked) =>
              setForceRegenerate(checked === true)
            }
          />
          <Label
            htmlFor="force-regen-asset"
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
