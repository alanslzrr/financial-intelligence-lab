"use client"

import {
  AreaChart,
  Area,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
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
}

const chartConfig = {
  predicted_price: {
    label: "Predicted Price",
    color: "hsl(var(--foreground))",
  },
  confidence_upper: {
    label: "Upper Bound",
    color: "hsl(var(--muted-foreground))",
  },
  confidence_lower: {
    label: "Lower Bound",
    color: "hsl(var(--muted-foreground))",
  },
} satisfies ChartConfig

interface ChartDataPoint {
  date: string
  predicted_price: number
  confidence_upper: number | null
  confidence_lower: number | null
  band?: [number | null, number | null]
}

export function ForecastChart({ forecasts, symbol }: ForecastChartProps) {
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

  return (
    <ChartContainer config={chartConfig} className="h-64 w-full">
      <AreaChart data={data} margin={{ top: 4, right: 4, bottom: 0, left: 8 }}>
        <defs>
          <linearGradient id="fillPrice" x1="0" y1="0" x2="0" y2="1">
            <stop
              offset="5%"
              stopColor="hsl(var(--foreground))"
              stopOpacity={0.15}
            />
            <stop
              offset="95%"
              stopColor="hsl(var(--foreground))"
              stopOpacity={0}
            />
          </linearGradient>
          <linearGradient id="fillBand" x1="0" y1="0" x2="0" y2="1">
            <stop
              offset="5%"
              stopColor="hsl(var(--muted-foreground))"
              stopOpacity={0.1}
            />
            <stop
              offset="95%"
              stopColor="hsl(var(--muted-foreground))"
              stopOpacity={0}
            />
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
          tick={{ fontSize: 11, fontFamily: "var(--font-mono)" }}
          tickLine={false}
          axisLine={false}
          tickFormatter={(v: number) => `$${v.toFixed(0)}`}
          width={56}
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
        {hasConfidence && (
          <>
            <Area
              type="monotone"
              dataKey="confidence_upper"
              stroke="hsl(var(--muted-foreground))"
              strokeWidth={1}
              strokeDasharray="4 2"
              fill="url(#fillBand)"
              dot={false}
            />
            <Area
              type="monotone"
              dataKey="confidence_lower"
              stroke="hsl(var(--muted-foreground))"
              strokeWidth={1}
              strokeDasharray="4 2"
              fill="transparent"
              dot={false}
            />
          </>
        )}
        <Area
          type="monotone"
          dataKey="predicted_price"
          stroke="hsl(var(--foreground))"
          strokeWidth={2}
          fill="url(#fillPrice)"
          dot={false}
          activeDot={{ r: 4 }}
        />
      </AreaChart>
    </ChartContainer>
  )
}
