"use client"

import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Cell,
} from "recharts"
import {
  ChartContainer,
  ChartTooltip,
  ChartTooltipContent,
  type ChartConfig,
} from "@/components/ui/chart"
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { StatCard } from "@/components/shared/stat-card"
import type { OptimizationResponse } from "@/types"

interface WeightsComparisonProps {
  data: OptimizationResponse
}

const chartConfig = {
  weight: {
    label: "Weight",
    color: "hsl(var(--foreground))",
  },
} satisfies ChartConfig

export function WeightsComparison({ data }: WeightsComparisonProps) {
  const chartData = data.weights.map((w) => ({
    symbol: w.symbol,
    weight: parseFloat((w.weight * 100).toFixed(2)),
  }))

  return (
    <div className="flex flex-col gap-4">
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
        <StatCard
          label="Expected Return"
          value={`${(data.expected_annual_return * 100).toFixed(2)}%`}
          description="Annualized"
        />
        <StatCard
          label="Expected Volatility"
          value={`${(data.expected_annual_volatility * 100).toFixed(2)}%`}
          description="Annualized"
        />
        <StatCard
          label="Sharpe Ratio"
          value={data.sharpe_ratio.toFixed(3)}
          description={`Algorithm: ${data.algorithm.toUpperCase()}`}
        />
      </div>

      <Card>
        <CardHeader className="pb-2">
          <CardTitle className="text-sm font-medium text-muted-foreground">
            Optimized Weights
          </CardTitle>
        </CardHeader>
        <CardContent className="p-4 pt-0">
          <ChartContainer config={chartConfig} className="h-52 w-full">
            <BarChart
              data={chartData}
              margin={{ top: 4, right: 4, bottom: 0, left: 8 }}
            >
              <CartesianGrid
                strokeDasharray="3 3"
                className="stroke-border/40"
                vertical={false}
              />
              <XAxis
                dataKey="symbol"
                tick={{ fontSize: 11, fontFamily: "var(--font-mono)" }}
                tickLine={false}
                axisLine={false}
              />
              <YAxis
                tick={{ fontSize: 11 }}
                tickLine={false}
                axisLine={false}
                tickFormatter={(v: number) => `${v}%`}
                width={40}
              />
              <ChartTooltip
                content={
                  <ChartTooltipContent
                    formatter={(value) => [
                      `${value}%`,
                      "Weight",
                    ]}
                  />
                }
              />
              <Bar dataKey="weight" radius={[3, 3, 0, 0]}>
                {chartData.map((_, index) => (
                  <Cell
                    key={index}
                    fill="hsl(var(--foreground))"
                    fillOpacity={0.15 + (index % 4) * 0.15}
                  />
                ))}
              </Bar>
            </BarChart>
          </ChartContainer>
        </CardContent>
      </Card>

      <Card>
        <CardHeader className="pb-2">
          <CardTitle className="text-sm font-medium text-muted-foreground">
            Weight Breakdown
          </CardTitle>
        </CardHeader>
        <CardContent className="p-0">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Symbol</TableHead>
                <TableHead className="text-right font-mono">Weight</TableHead>
                <TableHead className="text-right font-mono">Allocation %</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {data.weights.map((w) => (
                <TableRow key={w.symbol}>
                  <TableCell className="font-mono font-medium">
                    {w.symbol}
                  </TableCell>
                  <TableCell className="text-right font-mono">
                    {w.weight.toFixed(4)}
                  </TableCell>
                  <TableCell className="text-right font-mono">
                    {(w.weight * 100).toFixed(2)}%
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </CardContent>
      </Card>
    </div>
  )
}
