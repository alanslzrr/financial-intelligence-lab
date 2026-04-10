"use client"

import {
  ComposedChart,
  Area,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  ReferenceLine,
} from "recharts"
import {
  ChartContainer,
  ChartTooltip,
  ChartTooltipContent,
  type ChartConfig,
} from "@/components/ui/chart"
import type { PriceForecast } from "@/types"

interface ForecastChartProps {
  forecasts: PriceForecast[]
  symbol: string
  currentPrice?: number | null
}

const chartConfig = {
  predicted_price: {
    label: "Predicted Price",
    color: "var(--chart-1)",
  },
  confidence_upper: {
    label: "Upper Bound",
    color: "var(--muted-foreground)",
  },
  confidence_lower: {
    label: "Lower Bound",
    color: "var(--muted-foreground)",
  },
} satisfies ChartConfig

interface ChartDataPoint {
  date: string
  predicted_price: number
  confidence_upper: number | null
  confidence_lower: number | null
}

export function ForecastChart({ forecasts, symbol, currentPrice }: ForecastChartProps) {
  const data: ChartDataPoint[] = forecasts.map((f) => ({
    date: new Date(f.date).toLocaleDateString(undefined, {
      month: "short",
      day: "numeric",
    }),
    predicted_price: f.predicted_price,
    confidence_upper: f.confidence_upper,
    confidence_lower: f.confidence_lower,
  }))

  const hasConfidence = forecasts.some(
    (f) => f.confidence_lower !== null && f.confidence_upper !== null
  )

  // compute tight Y-axis domain from all price values with padding
  const allValues = [
    ...forecasts.flatMap((f) => [
      f.predicted_price,
      ...(f.confidence_lower !== null ? [f.confidence_lower] : []),
      ...(f.confidence_upper !== null ? [f.confidence_upper] : []),
    ]),
    ...(currentPrice != null ? [currentPrice] : []),
  ]
  const minVal = Math.min(...allValues)
  const maxVal = Math.max(...allValues)
  const padding = (maxVal - minVal) * 0.15 || maxVal * 0.02
  const yDomain: [number, number] = [
    Math.floor((minVal - padding) * 100) / 100,
    Math.ceil((maxVal + padding) * 100) / 100,
  ]

  return (
    <ChartContainer config={chartConfig} className="h-80 w-full">
      <ComposedChart data={data} margin={{ top: 4, right: 4, bottom: 0, left: 8 }}>
        <defs>
          <linearGradient id="fillPrice" x1="0" y1="0" x2="0" y2="1">
            <stop offset="5%" stopColor="var(--color-predicted_price)" stopOpacity={0.25} />
            <stop offset="95%" stopColor="var(--color-predicted_price)" stopOpacity={0} />
          </linearGradient>
        </defs>
        <CartesianGrid strokeDasharray="3 3" className="stroke-border/40" />
        <XAxis
          dataKey="date"
          tick={{ fontSize: 11 }}
          tickLine={false}
          axisLine={false}
        />
        <YAxis
          domain={yDomain}
          tick={{ fontSize: 11, fontFamily: "var(--font-mono)" }}
          tickLine={false}
          axisLine={false}
          tickFormatter={(v: number) => `$${v.toFixed(2)}`}
          width={64}
        />
        <ChartTooltip
          content={
            <ChartTooltipContent
              labelFormatter={(label) => `${symbol} — ${label}`}
              formatter={(value) => [
                typeof value === "number" ? `$${value.toFixed(2)}` : String(value),
              ]}
            />
          }
        />
        {currentPrice != null && (
          <ReferenceLine
            y={currentPrice}
            stroke="var(--muted-foreground)"
            strokeDasharray="6 3"
            strokeOpacity={0.6}
            label={{
              value: `Current $${currentPrice.toFixed(2)}`,
              position: "insideTopRight",
              fontSize: 10,
              fill: "var(--muted-foreground)",
            }}
          />
        )}
        {hasConfidence && (
          <>
            <Line
              type="monotone"
              dataKey="confidence_upper"
              stroke="var(--color-confidence_upper)"
              strokeWidth={1}
              strokeDasharray="4 2"
              strokeOpacity={0.5}
              dot={false}
              connectNulls={false}
            />
            <Line
              type="monotone"
              dataKey="confidence_lower"
              stroke="var(--color-confidence_lower)"
              strokeWidth={1}
              strokeDasharray="4 2"
              strokeOpacity={0.5}
              dot={false}
              connectNulls={false}
            />
          </>
        )}
        <Area
          type="monotone"
          dataKey="predicted_price"
          stroke="var(--color-predicted_price)"
          strokeWidth={2}
          fill="url(#fillPrice)"
          dot={false}
          activeDot={{ r: 4 }}
        />
      </ComposedChart>
    </ChartContainer>
  )
}
