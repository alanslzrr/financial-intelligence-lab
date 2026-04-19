"use client"

import * as React from "react"
import { toast } from "sonner"
import { Scale } from "lucide-react"
import { ApiError } from "@/lib/api-client"
import { useRebalancing } from "@/hooks/use-rebalancing"
import { useDecisionExplain } from "@/hooks/use-decision-explain"
import { usePortfolios } from "@/hooks/use-portfolios"
import { PageHeader } from "@/components/shared/page-header"
import { EmptyState } from "@/components/shared/empty-state"
import { ErrorAlert } from "@/components/shared/error-alert"
import { PortfolioSelector } from "@/components/shared/portfolio-selector"
import { ActionsTable } from "@/components/rebalancing/actions-table"
import { ExplainedPlan } from "@/components/rebalancing/decision/explained-plan"
import { Button } from "@/components/ui/button"
import { Label } from "@/components/ui/label"
import { Card, CardContent } from "@/components/ui/card"
import { Skeleton } from "@/components/ui/skeleton"
import { Slider } from "@/components/ui/slider"
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs"

type Mode = "standard" | "explained"

export default function RebalancingPage() {
  const [portfolioId, setPortfolioId] = React.useState("")
  const [riskTolerance, setRiskTolerance] = React.useState<number[]>([0.5])
  const [mode, setMode] = React.useState<Mode>("standard")
  const [isUnderDevelopment, setIsUnderDevelopment] = React.useState(false)

  const { data: portfolios, isLoading: portfoliosLoading } = usePortfolios()

  const standard = useRebalancing()
  const explained = useDecisionExplain()

  const isPending = standard.isPending || explained.isPending
  const error = mode === "standard" ? standard.error : explained.error

  function resetAll() {
    standard.reset()
    explained.reset()
  }

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    if (!portfolioId) return

    resetAll()
    setIsUnderDevelopment(false)

    const payload = {
      portfolio_id: portfolioId,
      risk_tolerance: riskTolerance[0],
      constraints: [],
    }

    const options = {
      onSuccess: () => {
        toast.success(
          mode === "explained"
            ? "Explained plan generated"
            : "Rebalancing plan generated"
        )
      },
      onError: (err: Error) => {
        if (err instanceof ApiError && err.statusCode === 501) {
          setIsUnderDevelopment(true)
        } else {
          toast.error(err.message)
        }
      },
    }

    if (mode === "explained") {
      explained.mutate(payload, options)
    } else {
      standard.mutate(payload, options)
    }
  }

  const riskValue = riskTolerance[0]
  const riskLabel =
    riskValue < 0.33
      ? "Conservative"
      : riskValue < 0.67
        ? "Moderate"
        : "Aggressive"

  const hasData =
    (mode === "standard" && standard.data) ||
    (mode === "explained" && explained.data)

  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        title="Portfolio Rebalancing"
        description="Get AI-powered rebalancing recommendations to align your portfolio with your risk tolerance."
      />

      <form onSubmit={handleSubmit} className="flex flex-col gap-4">
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <div className="flex flex-col gap-1.5">
            <Label>Portfolio</Label>
            {portfoliosLoading ? (
              <Skeleton className="h-8 w-48 rounded-lg" />
            ) : (
              <PortfolioSelector
                portfolios={portfolios ?? []}
                value={portfolioId}
                onChange={(next) => {
                  setPortfolioId(next)
                  // stale plan data from the previous portfolio must not
                  // linger while the user picks a new target.
                  resetAll()
                  setIsUnderDevelopment(false)
                }}
              />
            )}
          </div>

          <div className="flex flex-col gap-2">
            <div className="flex items-center justify-between">
              <Label>Risk Tolerance</Label>
              <span className="text-xs font-medium text-muted-foreground">
                {riskLabel}{" "}
                <span className="font-mono">({riskValue.toFixed(2)})</span>
              </span>
            </div>
            <Slider
              min={0}
              max={1}
              step={0.01}
              value={riskTolerance}
              onValueChange={(val) => setRiskTolerance(Array.isArray(val) ? [...val] : [val])}
              className="max-w-xs"
            />
            <div className="flex justify-between max-w-xs">
              <span className="text-xs text-muted-foreground">0.00</span>
              <span className="text-xs text-muted-foreground">1.00</span>
            </div>
          </div>
        </div>

        <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex flex-col gap-1.5">
            <Label className="text-xs text-muted-foreground">Plan type</Label>
            <Tabs
              value={mode}
              onValueChange={(value) => {
                setMode(value as Mode)
                resetAll()
                setIsUnderDevelopment(false)
              }}
            >
              <TabsList>
                <TabsTrigger value="standard">Standard</TabsTrigger>
                <TabsTrigger value="explained">Explained</TabsTrigger>
              </TabsList>
            </Tabs>
            <p className="text-[11px] text-muted-foreground">
              {mode === "explained"
                ? "Runs the optimizer and adds a bias audit, per-ticker timing, devil's advocate, and a final report. Takes longer."
                : "Runs the optimizer and returns target weights and trade actions."}
            </p>
          </div>

          <Button type="submit" disabled={isPending || !portfolioId}>
            {isPending
              ? "Generating…"
              : mode === "explained"
                ? "Generate Explained Plan"
                : "Generate Plan"}
          </Button>
        </div>
      </form>

      {isUnderDevelopment && (
        <Card>
          <CardContent className="p-4">
            <p className="text-sm text-muted-foreground">
              This feature is under development. Portfolio rebalancing will be
              available in a future release.
            </p>
          </CardContent>
        </Card>
      )}

      {error && !isUnderDevelopment && <ErrorAlert message={error.message} />}

      {isPending && (
        <div className="flex flex-col gap-4">
          <div className="grid grid-cols-3 gap-3">
            {Array.from({ length: 3 }).map((_, i) => (
              <Skeleton key={i} className="h-20 rounded-lg" />
            ))}
          </div>
          <Skeleton className="h-48 w-full rounded-xl" />
          <Skeleton className="h-24 w-full rounded-xl" />
        </div>
      )}

      {!isPending && mode === "standard" && standard.data && (
        <ActionsTable data={standard.data} />
      )}

      {!isPending && mode === "explained" && explained.data && (
        <ExplainedPlan data={explained.data} />
      )}

      {!hasData && !isPending && !error && !isUnderDevelopment && (
        <EmptyState
          icon={Scale}
          title="Select a portfolio to rebalance"
          description="Choose a portfolio and set your risk tolerance above, then click Generate Plan."
        />
      )}

      <p className="text-xs text-muted-foreground">
        Rebalancing recommendations are generated using AI and are for
        informational purposes only. Always consult a financial advisor before
        making investment decisions.
      </p>
    </div>
  )
}
