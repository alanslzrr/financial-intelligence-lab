"use client"

import * as React from "react"
import { toast } from "sonner"
import { Scale } from "lucide-react"
import { ApiError } from "@/lib/api-client"
import { useRebalancing } from "@/hooks/use-rebalancing"
import { usePortfolios } from "@/hooks/use-portfolios"
import { PageHeader } from "@/components/shared/page-header"
import { EmptyState } from "@/components/shared/empty-state"
import { ErrorAlert } from "@/components/shared/error-alert"
import { PortfolioSelector } from "@/components/shared/portfolio-selector"
import { ActionsTable } from "@/components/rebalancing/actions-table"
import { Button } from "@/components/ui/button"
import { Label } from "@/components/ui/label"
import { Card, CardContent } from "@/components/ui/card"
import { Skeleton } from "@/components/ui/skeleton"
import { Slider } from "@/components/ui/slider"

export default function RebalancingPage() {
  const [portfolioId, setPortfolioId] = React.useState("")
  const [riskTolerance, setRiskTolerance] = React.useState<number[]>([0.5])
  const [isUnderDevelopment, setIsUnderDevelopment] = React.useState(false)

  const { data: portfolios, isLoading: portfoliosLoading } = usePortfolios()
  const { mutate: rebalance, data, isPending, error, reset } = useRebalancing()

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    if (!portfolioId) return

    reset()
    setIsUnderDevelopment(false)

    rebalance(
      { portfolio_id: portfolioId, risk_tolerance: riskTolerance[0], constraints: [] },
      {
        onSuccess: () => {
          toast.success("Rebalancing plan generated")
        },
        onError: (err) => {
          if (err instanceof ApiError && err.statusCode === 501) {
            setIsUnderDevelopment(true)
          } else {
            toast.error(err.message)
          }
        },
      }
    )
  }

  const riskValue = riskTolerance[0]
  const riskLabel =
    riskValue < 0.33
      ? "Conservative"
      : riskValue < 0.67
        ? "Moderate"
        : "Aggressive"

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
                onChange={setPortfolioId}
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

        <div>
          <Button type="submit" disabled={isPending || !portfolioId}>
            {isPending ? "Generating…" : "Generate Plan"}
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

      {data && !isPending && <ActionsTable data={data} />}

      {!data && !isPending && !error && !isUnderDevelopment && (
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
