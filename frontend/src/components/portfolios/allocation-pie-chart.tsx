"use client"

import { PieChart } from "lucide-react"
import { Pie, PieChart as RechartsPieChart, Cell } from "recharts"

import type { PortfolioAsset } from "@/types"
import { EmptyState } from "@/components/shared/empty-state"
import {
  ChartContainer,
  ChartTooltip,
  ChartTooltipContent,
  ChartLegend,
  ChartLegendContent,
  type ChartConfig,
} from "@/components/ui/chart"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"

interface AllocationPieChartProps {
  assets: PortfolioAsset[]
}

const CHART_COLORS = [
  "var(--chart-1)",
  "var(--chart-2)",
  "var(--chart-3)",
  "var(--chart-4)",
  "var(--chart-5)",
]

export function AllocationPieChart({ assets }: AllocationPieChartProps) {
  if (!assets || assets.length === 0) {
    return (
      <Card>
        <CardHeader>
          <CardTitle className="text-sm font-medium">Allocation</CardTitle>
        </CardHeader>
        <CardContent>
          <EmptyState
            icon={PieChart}
            title="No positions"
            description="Add operations to see your allocation."
          />
        </CardContent>
      </Card>
    )
  }

  const totalValue = assets.reduce(
    (sum, a) => sum + parseFloat(a.position_value),
    0
  )

  const chartData = assets.map((asset, index) => ({
    name: asset.asset_symbol,
    value: parseFloat(asset.position_value),
    fill: CHART_COLORS[index % CHART_COLORS.length],
  }))

  const chartConfig: ChartConfig = assets.reduce(
    (cfg, asset, index) => ({
      ...cfg,
      [asset.asset_symbol]: {
        label: asset.asset_symbol,
        color: CHART_COLORS[index % CHART_COLORS.length],
      },
    }),
    {} as ChartConfig
  )

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-sm font-medium">Allocation</CardTitle>
      </CardHeader>
      <CardContent>
        <ChartContainer config={chartConfig} className="mx-auto aspect-square max-h-72">
          <RechartsPieChart>
            <ChartTooltip
              content={
                <ChartTooltipContent
                  formatter={(value) => {
                    const num = typeof value === "number" ? value : parseFloat(String(value))
                    const pct = totalValue > 0 ? ((num / totalValue) * 100).toFixed(1) : "0.0"
                    return (
                      <span className="font-mono tabular-nums">
                        {pct}%
                      </span>
                    )
                  }}
                />
              }
            />
            <Pie
              data={chartData}
              dataKey="value"
              nameKey="name"
              innerRadius={48}
              outerRadius={96}
              paddingAngle={2}
            >
              {chartData.map((entry, index) => (
                <Cell key={entry.name} fill={CHART_COLORS[index % CHART_COLORS.length]} />
              ))}
            </Pie>
            <ChartLegend content={<ChartLegendContent nameKey="name" />} />
          </RechartsPieChart>
        </ChartContainer>
      </CardContent>
    </Card>
  )
}
