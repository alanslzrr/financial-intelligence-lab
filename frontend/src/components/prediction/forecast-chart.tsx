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
    color: "hsl(var(--chart-1, 220 70% 50%))",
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
    <ChartContainer config={chartConfig} className="h-80 w-full">
      <AreaChart data={data} margin={{ top: 4, right: 4, bottom: 0, left: 8 }}>
        <defs>
          <linearGradient id="fillPrice" x1="0" y1="0" x2="0" y2="1">
            <stop
              offset="5%"
              stopColor="var(--color-predicted_price, hsl(220 70% 50%))"
              stopOpacity={0.2}
            />
            <stop
              offset="95%"
              stopColor="var(--color-predicted_price, hsl(220 70% 50%))"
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
              stroke="hsl(var(--muted-foreground) / 0.4)"
              strokeWidth={1}
              strokeDasharray="4 2"
              fill="hsl(var(--muted-foreground) / 0.08)"
              dot={false}
            />
            <Area
              type="monotone"
              dataKey="confidence_lower"
              stroke="hsl(var(--muted-foreground) / 0.4)"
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
          stroke="var(--color-predicted_price, hsl(220 70% 50%))"
          strokeWidth={2}
          fill="url(#fillPrice)"
          dot={false}
          activeDot={{ r: 4 }}
        />
      </AreaChart>
    </ChartContainer>
  )
}
