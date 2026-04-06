"use client"

import * as React from "react"
import { toast } from "sonner"
import { SlidersHorizontal } from "lucide-react"
import { ApiError } from "@/lib/api-client"
import { useOptimization } from "@/hooks/use-optimization"
import { usePortfolios } from "@/hooks/use-portfolios"
import { PageHeader } from "@/components/shared/page-header"
import { EmptyState } from "@/components/shared/empty-state"
import { ErrorAlert } from "@/components/shared/error-alert"
import { PortfolioSelector } from "@/components/shared/portfolio-selector"
import { WeightsComparison } from "@/components/optimization/weights-comparison"
import { Button } from "@/components/ui/button"
import { Label } from "@/components/ui/label"
import { Input } from "@/components/ui/input"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Skeleton } from "@/components/ui/skeleton"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import type { OptimizationRequest } from "@/types"

export default function OptimizationPage() {
  const [portfolioId, setPortfolioId] = React.useState("")
  const [algorithm, setAlgorithm] = React.useState<"genetic" | "pso">("genetic")
  const [generations, setGenerations] = React.useState("100")
  const [riskFreeRate, setRiskFreeRate] = React.useState("0.02")
  const [objective, setObjective] = React.useState<
    "sharpe" | "min_variance" | "max_return"
  >("sharpe")
  const [isUnderDevelopment, setIsUnderDevelopment] = React.useState(false)

  const { data: portfolios, isLoading: portfoliosLoading } = usePortfolios()
  const { mutate: optimize, data, isPending, error, reset } = useOptimization()

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    if (!portfolioId) return

    reset()
    setIsUnderDevelopment(false)

    const request: OptimizationRequest = {
      portfolio_id: portfolioId,
      algorithm,
      generations: Number(generations),
      risk_free_rate: Number(riskFreeRate),
      objective,
    }

    optimize(request, {
      onSuccess: () => {
        toast.success("Portfolio optimization complete")
      },
      onError: (err) => {
        if (err instanceof ApiError && err.statusCode === 501) {
          setIsUnderDevelopment(true)
        } else {
          toast.error(err.message)
        }
      },
    })
  }

  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        title="Portfolio Optimization"
        description="Optimize portfolio weights using genetic algorithms or particle swarm optimization."
      />

      <Card>
        <CardHeader className="pb-4">
          <CardTitle className="text-sm font-medium">Optimization Parameters</CardTitle>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleSubmit} className="flex flex-col gap-4">
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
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

              <div className="flex flex-col gap-1.5">
                <Label htmlFor="opt-algorithm">Algorithm</Label>
                <Select
                  value={algorithm}
                  onValueChange={(val) => {
                    if (val) setAlgorithm(val as "genetic" | "pso")
                  }}
                >
                  <SelectTrigger id="opt-algorithm" className="w-full">
                    <SelectValue placeholder="Select algorithm" />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="genetic">Genetic Algorithm</SelectItem>
                    <SelectItem value="pso">Particle Swarm (PSO)</SelectItem>
                  </SelectContent>
                </Select>
              </div>

              <div className="flex flex-col gap-1.5">
                <Label htmlFor="opt-objective">Objective</Label>
                <Select
                  value={objective}
                  onValueChange={(val) => {
                    if (val)
                      setObjective(val as "sharpe" | "min_variance" | "max_return")
                  }}
                >
                  <SelectTrigger id="opt-objective" className="w-full">
                    <SelectValue placeholder="Select objective" />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="sharpe">Maximize Sharpe</SelectItem>
                    <SelectItem value="min_variance">Minimize Variance</SelectItem>
                    <SelectItem value="max_return">Maximize Return</SelectItem>
                  </SelectContent>
                </Select>
              </div>

              <div className="flex flex-col gap-1.5">
                <Label htmlFor="opt-generations">Generations</Label>
                <Input
                  id="opt-generations"
                  type="number"
                  min="10"
                  max="1000"
                  value={generations}
                  onChange={(e) => setGenerations(e.target.value)}
                  className="font-mono"
                />
              </div>

              <div className="flex flex-col gap-1.5">
                <Label htmlFor="opt-rfr">Risk-Free Rate</Label>
                <Input
                  id="opt-rfr"
                  type="number"
                  step="0.001"
                  min="0"
                  max="1"
                  value={riskFreeRate}
                  onChange={(e) => setRiskFreeRate(e.target.value)}
                  className="font-mono"
                  placeholder="0.02"
                />
              </div>
            </div>

            <div className="flex justify-end">
              <Button type="submit" disabled={isPending || !portfolioId}>
                {isPending ? "Optimizing..." : "Run Optimization"}
              </Button>
            </div>
          </form>
        </CardContent>
      </Card>

      {isUnderDevelopment && (
        <Card>
          <CardContent className="p-4">
            <p className="text-sm text-muted-foreground">
              This feature is under development. Portfolio optimization will be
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
          <Skeleton className="h-52 w-full rounded-xl" />
          <Skeleton className="h-40 w-full rounded-xl" />
        </div>
      )}

      {data && !isPending && <WeightsComparison data={data} />}

      {!data && !isPending && !error && !isUnderDevelopment && (
        <EmptyState
          icon={SlidersHorizontal}
          title="Configure optimization parameters"
          description="Select a portfolio and algorithm settings above, then run the optimization."
        />
      )}
    </div>
  )
}
