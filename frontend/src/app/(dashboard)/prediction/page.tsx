"use client"

import * as React from "react"
import { toast } from "sonner"
import { TrendingUp } from "lucide-react"
import { ApiError } from "@/lib/api-client"
import { usePrediction } from "@/hooks/use-prediction"
import { PageHeader } from "@/components/shared/page-header"
import { EmptyState } from "@/components/shared/empty-state"
import { ErrorAlert } from "@/components/shared/error-alert"
import { StatCard } from "@/components/shared/stat-card"
import { ForecastChart } from "@/components/prediction/forecast-chart"
import { Input } from "@/components/ui/input"
import { Button } from "@/components/ui/button"
import { Label } from "@/components/ui/label"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Skeleton } from "@/components/ui/skeleton"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"

export default function PredictionPage() {
  const [symbol, setSymbol] = React.useState("")
  const [horizon, setHorizon] = React.useState("30")
  const [modelType, setModelType] = React.useState<"lstm" | "transformer">("lstm")
  const [isUnderDevelopment, setIsUnderDevelopment] = React.useState(false)

  const { mutate: predict, data, isPending, error, reset } = usePrediction()

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    const trimmed = symbol.trim().toUpperCase()
    if (!trimmed) return

    reset()
    setIsUnderDevelopment(false)

    predict(
      { symbol: trimmed, horizon_days: Number(horizon), model_type: modelType },
      {
        onSuccess: () => {
          toast.success(`Forecast generated for ${trimmed}`)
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

  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        title="Price Prediction"
        description="Generate AI-powered price forecasts using LSTM or Transformer models."
      />

      <form onSubmit={handleSubmit} className="flex flex-col gap-4">
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="pred-symbol">Asset Symbol</Label>
            <Input
              id="pred-symbol"
              placeholder="e.g. AAPL"
              value={symbol}
              onChange={(e) => setSymbol(e.target.value)}
              className="font-mono"
              autoComplete="off"
            />
          </div>

          <div className="flex flex-col gap-1.5">
            <Label htmlFor="pred-horizon">Horizon (days)</Label>
            <Select
              value={horizon}
              onValueChange={(val) => {
                if (val) setHorizon(val)
              }}
            >
              <SelectTrigger id="pred-horizon" className="w-full">
                <SelectValue placeholder="Select horizon" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="7">7 days</SelectItem>
                <SelectItem value="14">14 days</SelectItem>
                <SelectItem value="30">30 days</SelectItem>
                <SelectItem value="60">60 days</SelectItem>
                <SelectItem value="90">90 days</SelectItem>
              </SelectContent>
            </Select>
          </div>

          <div className="flex flex-col gap-1.5">
            <Label htmlFor="pred-model">Model Type</Label>
            <Select
              value={modelType}
              onValueChange={(val) => {
                if (val) setModelType(val as "lstm" | "transformer")
              }}
            >
              <SelectTrigger id="pred-model" className="w-full">
                <SelectValue placeholder="Select model" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="lstm">LSTM</SelectItem>
                <SelectItem value="transformer">Transformer</SelectItem>
              </SelectContent>
            </Select>
          </div>
        </div>

        <div>
          <Button type="submit" disabled={isPending || !symbol.trim()}>
            {isPending ? "Predicting…" : "Generate Forecast"}
          </Button>
        </div>
      </form>

      {isUnderDevelopment && (
        <Card>
          <CardContent className="p-4">
            <p className="text-sm text-muted-foreground">
              This feature is under development. Price prediction will be
              available in a future release.
            </p>
          </CardContent>
        </Card>
      )}

      {error && !isUnderDevelopment && <ErrorAlert message={error.message} />}

      {isPending && (
        <div className="flex flex-col gap-4">
          <Skeleton className="h-64 w-full rounded-xl" />
          <div className="grid grid-cols-2 gap-3">
            <Skeleton className="h-20 rounded-lg" />
            <Skeleton className="h-20 rounded-lg" />
          </div>
        </div>
      )}

      {data && !isPending && (
        <div className="flex flex-col gap-4">
          <Card>
            <CardHeader className="pb-2">
              <CardTitle className="text-sm font-medium text-muted-foreground">
                {data.symbol} &mdash; {data.horizon_days}-day forecast &middot;{" "}
                <span className="font-mono uppercase">{data.model_type}</span>
              </CardTitle>
            </CardHeader>
            <CardContent className="p-4 pt-0">
              <ForecastChart forecasts={data.forecasts} symbol={data.symbol} />
            </CardContent>
          </Card>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <StatCard
              label="MAE"
              value={data.mae !== null ? data.mae.toFixed(4) : "N/A"}
              description="Mean Absolute Error"
            />
            <StatCard
              label="RMSE"
              value={data.rmse !== null ? data.rmse.toFixed(4) : "N/A"}
              description="Root Mean Square Error"
            />
          </div>
        </div>
      )}

      {!data && !isPending && !error && !isUnderDevelopment && (
        <EmptyState
          icon={TrendingUp}
          title="Configure your forecast"
          description="Select a symbol, horizon, and model type above, then click Generate Forecast."
        />
      )}

      <p className="text-xs text-muted-foreground">
        Predictions are generated using machine learning models. Results are for
        informational purposes only and do not constitute financial advice.
      </p>
    </div>
  )
}
