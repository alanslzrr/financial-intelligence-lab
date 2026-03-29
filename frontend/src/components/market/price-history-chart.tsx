"use client"

import * as React from "react"
import { format, startOfWeek, startOfMonth } from "date-fns"
import {
  ComposedChart,
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Bar,
  ReferenceLine,
  ResponsiveContainer,
} from "recharts"
import type { HistoricalPriceResponse, PricePoint } from "@/types"
import type { CandleInterval } from "@/app/(dashboard)/market/page"
import { computeIndicators, type IndicatorData } from "@/lib/indicators"
import {
  Card,
  CardContent,
} from "@/components/ui/card"

interface PriceHistoryChartProps {
  data: HistoricalPriceResponse
  interval: CandleInterval
}

// -- ohlc aggregation --

interface OhlcRow {
  date: string
  open: number
  high: number
  low: number
  close: number
}

function aggregateCandles(prices: PricePoint[], interval: CandleInterval): OhlcRow[] {
  const daily: OhlcRow[] = prices.map((p) => ({
    date: p.timestamp,
    open: Number(p.open_price),
    high: Number(p.high_price),
    low: Number(p.low_price),
    close: Number(p.close_price),
  }))

  if (interval === "1d") return daily

  const groups = new Map<string, OhlcRow[]>()
  for (const row of daily) {
    const d = new Date(row.date)
    const key = interval === "1w"
      ? format(startOfWeek(d, { weekStartsOn: 1 }), "yyyy-MM-dd")
      : format(startOfMonth(d), "yyyy-MM")

    if (!groups.has(key)) groups.set(key, [])
    groups.get(key)!.push(row)
  }

  const result: OhlcRow[] = []
  for (const [key, rows] of groups) {
    result.push({
      date: key,
      open: rows[0].open,
      close: rows[rows.length - 1].close,
      high: Math.max(...rows.map((r) => r.high)),
      low: Math.min(...rows.map((r) => r.low)),
    })
  }
  return result.sort((a, b) => a.date.localeCompare(b.date))
}

// -- types --

interface CandleData {
  date: string
  open: number
  high: number
  low: number
  close: number
  bullish: boolean
  range: [number, number]
}

interface FullChartData extends CandleData, IndicatorData {}

const INTERVAL_LABELS: Record<CandleInterval, string> = { "1d": "Daily", "1w": "Weekly", "1m": "Monthly" }

function formatDate(dateStr: string, interval: CandleInterval): string {
  try {
    const d = new Date(dateStr)
    if (interval === "1m") return format(d, "MMM yy")
    if (interval === "1w") return format(d, "MMM d")
    return format(d, "MMM d")
  } catch { return dateStr }
}

// -- candle shape --

function CandleShape(props: Record<string, unknown>) {
  const { x, y, width, height, payload } = props as {
    x: number; y: number; width: number; height: number; payload: CandleData
  }
  if (!payload || !isFinite(x) || !isFinite(y) || !isFinite(width)) return null

  const centerX = x + width / 2
  const barHeight = Math.max(height, 1)
  const color = payload.bullish ? "var(--chart-2)" : "var(--chart-3)"

  const bodyHigh = Math.max(payload.open, payload.close)
  const bodyLow = Math.min(payload.open, payload.close)
  const bodyRange = bodyHigh - bodyLow

  let wickTop = y
  let wickBottom = y + barHeight

  if (bodyRange > 0) {
    const pxPerUnit = barHeight / bodyRange
    wickTop = y - (payload.high - bodyHigh) * pxPerUnit
    wickBottom = y + barHeight + (bodyLow - payload.low) * pxPerUnit
  } else {
    const totalRange = payload.high - payload.low
    if (totalRange > 0) {
      const pxPerUnit = (barHeight || 10) / totalRange
      wickTop = y - (payload.high - bodyHigh) * pxPerUnit
      wickBottom = y + barHeight + (bodyLow - payload.low) * pxPerUnit
    }
  }

  return (
    <g>
      <line x1={centerX} y1={wickTop} x2={centerX} y2={y} stroke={color} strokeWidth={1} />
      <rect x={x} y={y} width={width} height={barHeight} fill={color} rx={1} />
      <line x1={centerX} y1={y + barHeight} x2={centerX} y2={wickBottom} stroke={color} strokeWidth={1} />
    </g>
  )
}

// -- tooltips --

function CandleTooltipContent({ active, payload }: {
  active?: boolean
  payload?: Array<{ payload: CandleData }>
}) {
  if (!active || !payload?.length) return null
  const d = payload[0].payload
  const fmt = (v: number) => v.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 4 })
  const change = d.close - d.open
  const pct = d.open !== 0 ? (change / d.open) * 100 : 0

  return (
    <div className="rounded-lg border border-border/50 bg-background px-3 py-2 text-xs shadow-xl">
      <p className="mb-1 font-medium">{d.date}</p>
      <div className="grid grid-cols-2 gap-x-4 gap-y-0.5">
        <span className="text-muted-foreground">O</span><span className="font-mono text-right">{fmt(d.open)}</span>
        <span className="text-muted-foreground">H</span><span className="font-mono text-right">{fmt(d.high)}</span>
        <span className="text-muted-foreground">L</span><span className="font-mono text-right">{fmt(d.low)}</span>
        <span className="text-muted-foreground">C</span><span className="font-mono text-right">{fmt(d.close)}</span>
      </div>
      <div className="mt-1 border-t border-border/50 pt-1">
        <span className={`font-mono font-medium ${d.bullish ? "text-[var(--chart-2)]" : "text-[var(--chart-3)]"}`}>
          {change >= 0 ? "+" : ""}{fmt(change)} ({pct >= 0 ? "+" : ""}{pct.toFixed(2)}%)
        </span>
      </div>
    </div>
  )
}

function IndicatorTooltip({ active, payload, label }: {
  active?: boolean
  payload?: Array<{ dataKey: string; value: number; color: string }>
  label?: string
}) {
  if (!active || !payload?.length) return null
  return (
    <div className="rounded-lg border border-border/50 bg-background px-3 py-1.5 text-xs shadow-xl">
      <p className="mb-1 font-medium">{label}</p>
      {payload.filter((p) => p.value != null).map((p) => (
        <div key={p.dataKey} className="flex justify-between gap-3">
          <span className="text-muted-foreground uppercase">{p.dataKey}</span>
          <span className="font-mono" style={{ color: p.color }}>{p.value.toFixed(2)}</span>
        </div>
      ))}
    </div>
  )
}

// -- histogram bar --

function HistogramBar(props: Record<string, unknown>) {
  const { x, y, width, height, value } = props as {
    x: number; y: number; width: number; height: number; value: number
  }
  if (value == null || !isFinite(x)) return null
  const color = value >= 0 ? "var(--chart-2)" : "var(--chart-3)"
  return <rect x={x} y={y} width={width} height={Math.abs(height)} fill={color} opacity={0.6} rx={1} />
}

// -- main component --

export function PriceHistoryChart({ data, interval }: PriceHistoryChartProps) {
  const chartData: FullChartData[] = React.useMemo(() => {
    const aggregated = aggregateCandles(data.prices, interval)
    const candles: CandleData[] = aggregated.map((row) => ({
      date: formatDate(row.date, interval),
      open: row.open,
      high: row.high,
      low: row.low,
      close: row.close,
      bullish: row.close >= row.open,
      range: [Math.min(row.open, row.close), Math.max(row.open, row.close)] as [number, number],
    }))
    const indicators = computeIndicators(candles.map((c) => ({ date: c.date, close: c.close })))
    return candles.map((c, i) => ({ ...c, ...indicators[i] }))
  }, [data.prices, interval])

  // y domain
  const minPrice = Math.min(...chartData.map((d) => d.low))
  const maxPrice = Math.max(...chartData.map((d) => d.high))
  const pad = (maxPrice - minPrice) * 0.1 || 1
  const yDomain: [number, number] = [
    Math.floor((minPrice - pad) * 100) / 100,
    Math.ceil((maxPrice + pad) * 100) / 100,
  ]

  // x ticks
  const maxTicks = interval === "1d" ? 8 : interval === "1w" ? 6 : 4
  const tickStep = Math.max(1, Math.floor(chartData.length / maxTicks))
  const ticks = chartData.filter((_, i) => i % tickStep === 0).map((d) => d.date)

  // macd domain
  const allMacd = chartData.flatMap((d) => [d.macd, d.signal, d.histogram]).filter((v): v is number => v != null)
  const macdMax = allMacd.length > 0 ? Math.max(...allMacd.map(Math.abs)) * 1.2 : 1
  const macdDomain: [number, number] = [-macdMax, macdMax]

  const xAxisHidden = { dataKey: "date" as const, hide: true }
  const xAxisVisible = {
    dataKey: "date" as const,
    ticks,
    tick: { fontSize: 10 } as const,
    tickLine: false,
    axisLine: false,
  }

  return (
    <Card className="overflow-hidden">
      <CardContent className="flex flex-col gap-0 p-0">
        {/* header */}
        <div className="flex items-center justify-between px-4 py-3">
          <span className="text-xs font-medium text-muted-foreground">
            {INTERVAL_LABELS[interval]} · {data.currency}
          </span>
          <span className="text-[10px] text-muted-foreground">
            {chartData.length} candles
          </span>
        </div>

        {/* candlestick */}
        <div className="h-64 px-1">
          <ResponsiveContainer width="100%" height="100%" minWidth={0} minHeight={0}>
            <ComposedChart data={chartData} margin={{ top: 4, right: 4, bottom: 0, left: 0 }} syncId="mkt">
              <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" opacity={0.3} vertical={false} />
              <XAxis {...xAxisHidden} />
              <YAxis domain={yDomain} tick={{ fontSize: 10 }} tickLine={false} axisLine={false} tickFormatter={(v: number) => v.toFixed(2)} width={60} />
              <Tooltip content={<CandleTooltipContent />} cursor={{ fill: "hsl(var(--border))", opacity: 0.15 }} />
              <Bar dataKey="range" shape={<CandleShape />} isAnimationActive={false} />
            </ComposedChart>
          </ResponsiveContainer>
        </div>

        {/* rsi */}
        <div className="border-t border-border/30 px-4 pt-1.5">
          <span className="text-[10px] font-medium text-muted-foreground tracking-wider">RSI</span>
        </div>
        <div className="h-24 px-1">
          <ResponsiveContainer width="100%" height="100%" minWidth={0} minHeight={0}>
            <LineChart data={chartData} margin={{ top: 4, right: 4, bottom: 0, left: 0 }} syncId="mkt">
              <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" opacity={0.2} vertical={false} />
              <XAxis {...xAxisHidden} />
              <YAxis domain={[0, 100]} ticks={[30, 50, 70]} tick={{ fontSize: 9 }} tickLine={false} axisLine={false} width={60} />
              <Tooltip content={<IndicatorTooltip />} />
              <ReferenceLine y={70} stroke="var(--chart-3)" strokeDasharray="4 4" strokeOpacity={0.5} />
              <ReferenceLine y={50} stroke="var(--muted-foreground)" strokeDasharray="2 4" strokeOpacity={0.25} />
              <ReferenceLine y={30} stroke="var(--chart-2)" strokeDasharray="4 4" strokeOpacity={0.5} />
              <Line type="monotone" dataKey="rsi" stroke="var(--chart-4)" strokeWidth={1.5} dot={false} connectNulls={false} />
            </LineChart>
          </ResponsiveContainer>
        </div>

        {/* macd */}
        <div className="border-t border-border/30 px-4 pt-1.5">
          <span className="text-[10px] font-medium text-muted-foreground tracking-wider">MACD</span>
        </div>
        <div className="h-28 px-1 pb-1">
          <ResponsiveContainer width="100%" height="100%" minWidth={0} minHeight={0}>
            <ComposedChart data={chartData} margin={{ top: 4, right: 4, bottom: 0, left: 0 }} syncId="mkt">
              <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" opacity={0.2} vertical={false} />
              <XAxis {...xAxisVisible} />
              <YAxis domain={macdDomain} tick={{ fontSize: 9 }} tickLine={false} axisLine={false} tickFormatter={(v: number) => v.toFixed(2)} width={60} />
              <Tooltip content={<IndicatorTooltip />} />
              <ReferenceLine y={0} stroke="var(--muted-foreground)" strokeOpacity={0.3} />
              <Bar dataKey="histogram" shape={<HistogramBar />} isAnimationActive={false} />
              <Line type="monotone" dataKey="macd" stroke="var(--chart-1)" strokeWidth={1.5} dot={false} connectNulls={false} />
              <Line type="monotone" dataKey="signal" stroke="var(--chart-3)" strokeWidth={1.5} dot={false} connectNulls={false} strokeDasharray="4 2" />
            </ComposedChart>
          </ResponsiveContainer>
        </div>
      </CardContent>
    </Card>
  )
}
