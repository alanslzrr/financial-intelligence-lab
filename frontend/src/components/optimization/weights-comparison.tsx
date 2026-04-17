"use client"

import { CheckCircle2, Info, AlertTriangle } from "lucide-react"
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
import {
  Tooltip,
  TooltipTrigger,
  TooltipContent,
  TooltipProvider,
} from "@/components/ui/tooltip"
import { Badge } from "@/components/ui/badge"
import type { OptimizationResponse } from "@/types"

interface WeightsComparisonProps {
  data: OptimizationResponse
}

const CHART_COLORS = [
  "var(--chart-1)",
  "var(--chart-2)",
  "var(--chart-3)",
  "var(--chart-4)",
  "var(--chart-5)",
]

const chartConfig = {
  weight: {
    label: "Weight",
    color: "var(--chart-1)",
  },
} satisfies ChartConfig

export function WeightsComparison({ data }: WeightsComparisonProps) {
  const chartData = data.weights.map((w) => ({
    symbol: w.symbol,
    weight: parseFloat((w.weight * 100).toFixed(2)),
  }))

  return (
    <div className="flex flex-col gap-4">
      <TooltipProvider>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
          {/* Expected Return */}
          <Card>
            <CardContent className="p-6">
              <div className="flex items-center gap-1.5">
                <p className="text-sm text-muted-foreground">Expected Return</p>
                <Tooltip>
                  <TooltipTrigger>
                    <Info className="size-3.5 text-muted-foreground/60" />
                  </TooltipTrigger>
                  <TooltipContent>
                    The annualized expected portfolio return based on historical data and optimized weights.
                  </TooltipContent>
                </Tooltip>
              </div>
              <p className="mt-1 text-2xl font-bold font-mono tracking-tight">
                {(data.expected_annual_return * 100).toFixed(2)}%
              </p>
              <p className="mt-1 text-xs text-muted-foreground">Annualized</p>
            </CardContent>
          </Card>

          {/* Expected Volatility */}
          <Card>
            <CardContent className="p-6">
              <div className="flex items-center gap-1.5">
                <p className="text-sm text-muted-foreground">Expected Volatility</p>
                <Tooltip>
                  <TooltipTrigger>
                    <Info className="size-3.5 text-muted-foreground/60" />
                  </TooltipTrigger>
                  <TooltipContent>
                    Annualized standard deviation of returns. Lower values indicate less risk.
                  </TooltipContent>
                </Tooltip>
              </div>
              <p className="mt-1 text-2xl font-bold font-mono tracking-tight">
                {(data.expected_annual_volatility * 100).toFixed(2)}%
              </p>
              <p className="mt-1 text-xs text-muted-foreground">Annualized</p>
            </CardContent>
          </Card>

          {/* Sharpe Ratio */}
          <Card>
            <CardContent className="p-6">
              <div className="flex items-center gap-1.5">
                <p className="text-sm text-muted-foreground">Sharpe Ratio</p>
                <Tooltip>
                  <TooltipTrigger>
                    <Info className="size-3.5 text-muted-foreground/60" />
                  </TooltipTrigger>
                  <TooltipContent>
                    Risk-adjusted return metric. Higher is better. Values above 1.0 are generally considered good.
                  </TooltipContent>
                </Tooltip>
              </div>
              <p className="mt-1 text-2xl font-bold font-mono tracking-tight">
                {data.sharpe_ratio.toFixed(3)}
              </p>
              <p className="mt-1 text-xs text-muted-foreground">Risk-adjusted return</p>
            </CardContent>
          </Card>
        </div>
      </TooltipProvider>

      <Card>
        <CardContent className="flex flex-col gap-2 p-4 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex items-center gap-2">
            {data.constraint_check_passed ? (
              <CheckCircle2 className="size-4 text-emerald-500" />
            ) : (
              <AlertTriangle className="size-4 text-amber-500" />
            )}
            <span className="text-sm">
              {data.constraint_check_passed
                ? "Constraints certified"
                : "Constraints need review"}
            </span>
          </div>
          <div className="flex flex-wrap gap-1.5">
            {data.solver_status && (
              <Badge variant="outline" className="text-[10px]">
                {data.solver_status}
              </Badge>
            )}
            {data.constraint_violations.map((violation) => (
              <Badge key={violation} variant="secondary" className="text-[10px]">
                {violation}
              </Badge>
            ))}
          </div>
        </CardContent>
      </Card>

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
                    fill={CHART_COLORS[index % CHART_COLORS.length]}
                    fillOpacity={0.85}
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
