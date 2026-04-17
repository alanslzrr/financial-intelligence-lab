"use client"

import * as React from "react"
import { toast } from "sonner"
import { TrendingUp, Info } from "lucide-react"
import { ApiError } from "@/lib/api-client"
import { usePrediction } from "@/hooks/use-prediction"
import { PageHeader } from "@/components/shared/page-header"
import { EmptyState } from "@/components/shared/empty-state"
import { ErrorAlert } from "@/components/shared/error-alert"
import { ForecastChart } from "@/components/prediction/forecast-chart"
import { ForecastTable } from "@/components/prediction/forecast-table"
import { Input } from "@/components/ui/input"
import { Button } from "@/components/ui/button"
import { Label } from "@/components/ui/label"
import { Badge } from "@/components/ui/badge"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Skeleton } from "@/components/ui/skeleton"
import { Tabs, TabsList, TabsTrigger, TabsContent } from "@/components/ui/tabs"
import {
  Tooltip,
  TooltipTrigger,
  TooltipContent,
  TooltipProvider,
} from "@/components/ui/tooltip"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"

function metricColor(value: number | null, metric: "mae" | "rmse") {
  if (value === null) return "text-muted-foreground"
  if (metric === "rmse") {
    if (value < 0.05) return "text-emerald-500"
    if (value < 0.15) return "text-amber-500"
    return "text-red-500"
  }
  // mae
  if (value < 0.03) return "text-emerald-500"
  if (value < 0.1) return "text-amber-500"
  return "text-red-500"
}

const HORIZONS = [
  { value: "1", label: "1 day" },
  { value: "3", label: "3 days" },
  { value: "5", label: "5 days" },
]

const SOURCE_LABELS: Record<string, string> = {
  persisted_lstm_model: "Persisted LSTM",
  artifact_prediction_table: "Notebook artifact",
  naive_5d_return_fallback: "Naive fallback",
}

export default function PredictionPage() {
  const [symbol, setSymbol] = React.useState("")
  const [horizon, setHorizon] = React.useState("5")
  const [isUnderDevelopment, setIsUnderDevelopment] = React.useState(false)

  const { mutate: predict, data, isPending, error, reset } = usePrediction()

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    const trimmed = symbol.trim().toUpperCase()
    if (!trimmed) return

    reset()
    setIsUnderDevelopment(false)

    predict(
      { symbol: trimmed, horizon_days: Number(horizon), model_type: "lstm" },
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

  const priceRange = React.useMemo(() => {
    if (!data?.forecasts.length) return null
    const prices = data.forecasts.map((f) => f.predicted_price)
    return { min: Math.min(...prices), max: Math.max(...prices) }
  }, [data])

  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        title="Price Prediction"
        description="Generate price forecasts using the LSTM model trained on historical data and technical indicators."
      />

      {/* Form Card */}
      <Card>
        <CardHeader className="pb-4">
          <CardTitle className="text-sm font-medium">Forecast Parameters</CardTitle>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleSubmit} className="flex flex-col gap-4">
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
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
                    {HORIZONS.map((opt) => (
                      <SelectItem key={opt.value} value={opt.value}>
                        {opt.label}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
                <p className="text-[10px] text-muted-foreground">
                  LSTM predicts 5-day forward returns. Max horizon: 5 days.
                </p>
              </div>
            </div>

            <div className="flex justify-end">
              <Button type="submit" disabled={isPending || !symbol.trim()}>
                {isPending ? "Predicting..." : "Generate Forecast"}
              </Button>
            </div>
          </form>
        </CardContent>
      </Card>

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
          <Skeleton className="h-80 w-full rounded-xl" />
          <div className="grid grid-cols-2 gap-3">
            <Skeleton className="h-24 rounded-lg" />
            <Skeleton className="h-24 rounded-lg" />
          </div>
        </div>
      )}

      {data && !isPending && (
        <div className="flex flex-col gap-4">
          {/* Results Card with Tabs */}
          <Card>
            <CardHeader className="pb-2">
              <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
                <CardTitle className="text-sm font-medium text-muted-foreground">
                  {data.symbol} &mdash; {data.horizon_days}-day forecast
                </CardTitle>
                <div className="flex flex-wrap items-center gap-1.5">
                  <Badge variant="secondary" className="font-mono uppercase text-[10px]">
                    LSTM
                  </Badge>
                  {data.source && (
                    <Badge variant="outline" className="text-[10px]">
                      {SOURCE_LABELS[data.source] ?? data.source}
                    </Badge>
                  )}
                  <Badge variant="outline" className="text-[10px]">
                    {data.horizon_days} days
                  </Badge>
                  {priceRange && (
                    <Badge variant="outline" className="font-mono text-[10px]">
                      ${priceRange.min.toFixed(0)} &mdash; ${priceRange.max.toFixed(0)}
                    </Badge>
                  )}
                </div>
              </div>
            </CardHeader>
            <CardContent className="p-4 pt-0">
              <Tabs defaultValue="chart">
                <TabsList className="mb-3">
                  <TabsTrigger value="chart">Chart</TabsTrigger>
                  <TabsTrigger value="data">Data</TabsTrigger>
                </TabsList>
                <TabsContent value="chart">
                  <ForecastChart forecasts={data.forecasts} symbol={data.symbol} currentPrice={data.current_price} />
                </TabsContent>
                <TabsContent value="data">
                  <ForecastTable forecasts={data.forecasts} />
                </TabsContent>
              </Tabs>
            </CardContent>
          </Card>

          {/* Stat Cards with Tooltips */}
          <TooltipProvider>
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
              <Card>
                <CardContent className="p-6">
                  <div className="flex items-center gap-1.5">
                    <p className="text-sm text-muted-foreground">Current Price</p>
                    <Tooltip>
                      <TooltipTrigger>
                        <Info className="size-3.5 text-muted-foreground/60" />
                      </TooltipTrigger>
                      <TooltipContent>
                        The last closing price used as the baseline for the forecast.
                      </TooltipContent>
                    </Tooltip>
                  </div>
                  <p className="mt-1 text-2xl font-bold font-mono tracking-tight">
                    {data.current_price !== null && data.current_price !== undefined
                      ? `$${data.current_price.toFixed(2)}`
                      : "N/A"}
                  </p>
                  <p className="mt-1 text-xs text-muted-foreground">Last close</p>
                </CardContent>
              </Card>

              <Card>
                <CardContent className="p-6">
                  <div className="flex items-center gap-1.5">
                    <p className="text-sm text-muted-foreground">MAE</p>
                    <Tooltip>
                      <TooltipTrigger>
                        <Info className="size-3.5 text-muted-foreground/60" />
                      </TooltipTrigger>
                      <TooltipContent>
                        Mean Absolute Error measures the average magnitude of prediction errors. Lower is better.
                      </TooltipContent>
                    </Tooltip>
                  </div>
                  <p className={`mt-1 text-2xl font-bold font-mono tracking-tight ${metricColor(data.mae, "mae")}`}>
                    {data.mae !== null ? data.mae.toFixed(4) : "N/A"}
                  </p>
                  <p className="mt-1 text-xs text-muted-foreground">Mean Absolute Error</p>
                </CardContent>
              </Card>

              <Card>
                <CardContent className="p-6">
                  <div className="flex items-center gap-1.5">
                    <p className="text-sm text-muted-foreground">RMSE</p>
                    <Tooltip>
                      <TooltipTrigger>
                        <Info className="size-3.5 text-muted-foreground/60" />
                      </TooltipTrigger>
                      <TooltipContent>
                        Root Mean Square Error penalizes larger errors more heavily. Lower is better.
                      </TooltipContent>
                    </Tooltip>
                  </div>
                  <p className={`mt-1 text-2xl font-bold font-mono tracking-tight ${metricColor(data.rmse, "rmse")}`}>
                    {data.rmse !== null ? data.rmse.toFixed(4) : "N/A"}
                  </p>
                  <p className="mt-1 text-xs text-muted-foreground">Root Mean Square Error</p>
                </CardContent>
              </Card>
            </div>
          </TooltipProvider>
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
        The source badge tells you whether this came from the persisted LSTM,
        a notebook artifact, or the last-resort naive fallback. Results are for
        informational purposes only and do not constitute financial advice.
      </p>
    </div>
  )
}
