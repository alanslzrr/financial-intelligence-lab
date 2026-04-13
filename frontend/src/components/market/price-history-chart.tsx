"use client"

import { useEffect, useRef, useMemo, useCallback } from "react"
import { format, startOfWeek, startOfMonth } from "date-fns"
import {
  createChart,
  CandlestickSeries,
  LineSeries,
  HistogramSeries,
  LineStyle,
  type IChartApi,
  type MouseEventParams,
  type Time,
} from "lightweight-charts"
import type { HistoricalPriceResponse, PricePoint } from "@/types"
import type { CandleInterval } from "@/app/(dashboard)/market/page"
import { computeIndicators, type IndicatorData } from "@/lib/indicators"
import { resolveAllColors, buildLwcThemeOptions } from "@/lib/lwc-theme"
import {
  toCandlestickData,
  toLineSeriesData,
  toHistogramSeriesData,
  normalizeDate,
} from "@/lib/lwc-transforms"
import { Card, CardContent } from "@/components/ui/card"

/* ── props ────────────────────────────────────────────── */

interface PriceHistoryChartProps {
  data: HistoricalPriceResponse
  interval: CandleInterval
}

/* ── ohlc aggregation (unchanged logic) ───────────────── */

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
    const key =
      interval === "1w"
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

/* ── constants ────────────────────────────────────────── */

const INTERVAL_LABELS: Record<CandleInterval, string> = {
  "1d": "Daily",
  "1w": "Weekly",
  "1m": "Monthly",
}

/* ── tooltip helpers ──────────────────────────────────── */

const fmt = (v: number) =>
  v.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 4 })

function buildTooltipHtml(
  ohlc: { open: number; high: number; low: number; close: number } | null,
  rsi: number | null,
  macd: number | null,
  signal: number | null,
  histogram: number | null,
  colors: { chart1: string; chart2: string; chart3: string; chart4: string }
): string {
  if (!ohlc) return ""

  const bullish = ohlc.close >= ohlc.open
  const change = ohlc.close - ohlc.open
  const pct = ohlc.open !== 0 ? (change / ohlc.open) * 100 : 0
  const changeColor = bullish ? colors.chart2 : colors.chart3

  let html = `
    <div style="display:grid;grid-template-columns:auto 1fr;gap:0 12px;font-variant-numeric:tabular-nums">
      <span style="opacity:.6">O</span><span style="text-align:right">${fmt(ohlc.open)}</span>
      <span style="opacity:.6">H</span><span style="text-align:right">${fmt(ohlc.high)}</span>
      <span style="opacity:.6">L</span><span style="text-align:right">${fmt(ohlc.low)}</span>
      <span style="opacity:.6">C</span><span style="text-align:right">${fmt(ohlc.close)}</span>
    </div>
    <div style="margin-top:4px;padding-top:4px;border-top:1px solid rgba(255,255,255,.1)">
      <span style="color:${changeColor};font-weight:500">
        ${change >= 0 ? "+" : ""}${fmt(change)} (${pct >= 0 ? "+" : ""}${pct.toFixed(2)}%)
      </span>
    </div>`

  const indicators: string[] = []
  if (rsi !== null)
    indicators.push(`<span style="opacity:.6">RSI</span><span style="color:${colors.chart4};text-align:right">${rsi.toFixed(2)}</span>`)
  if (macd !== null)
    indicators.push(`<span style="opacity:.6">MACD</span><span style="color:${colors.chart1};text-align:right">${macd.toFixed(2)}</span>`)
  if (signal !== null)
    indicators.push(`<span style="opacity:.6">Signal</span><span style="color:${colors.chart3};text-align:right">${signal.toFixed(2)}</span>`)
  if (histogram !== null)
    indicators.push(`<span style="opacity:.6">Hist</span><span style="text-align:right">${histogram.toFixed(2)}</span>`)

  if (indicators.length > 0) {
    html += `<div style="margin-top:4px;padding-top:4px;border-top:1px solid rgba(255,255,255,.1);display:grid;grid-template-columns:auto 1fr;gap:0 12px">${indicators.join("")}</div>`
  }

  return html
}

/* ── pane height helper ───────────────────────────────── */

function applyPaneHeights(chart: IChartApi, totalHeight: number) {
  const panes = chart.panes()
  if (panes.length < 3) return
  const main = Math.floor(totalHeight * 0.6)
  const rsi = Math.floor(totalHeight * 0.2)
  const macd = totalHeight - main - rsi
  panes[0].setHeight(main)
  panes[1].setHeight(rsi)
  panes[2].setHeight(macd)
}

/* ── main component ───────────────────────────────────── */

export function PriceHistoryChart({ data, interval }: PriceHistoryChartProps) {
  const containerRef = useRef<HTMLDivElement>(null)
  const chartRef = useRef<IChartApi | null>(null)
  const tooltipRef = useRef<HTMLDivElement>(null)

  // data processing — same logic as before
  const { candles, indicators } = useMemo(() => {
    const aggregated = aggregateCandles(data.prices, interval)
    const ind = computeIndicators(
      aggregated.map((c) => ({ date: c.date, close: c.close }))
    )
    return { candles: aggregated, indicators: ind }
  }, [data.prices, interval])

  // build a lookup of normalised date → indicator row for the tooltip
  const indicatorMap = useMemo(() => {
    const map = new Map<string, IndicatorData>()
    for (const ind of indicators) {
      map.set(normalizeDate(ind.date), ind)
    }
    return map
  }, [indicators])

  // build a lookup of normalised date → ohlc for the tooltip
  const ohlcMap = useMemo(() => {
    const map = new Map<string, OhlcRow>()
    for (const c of candles) {
      map.set(normalizeDate(c.date), c)
    }
    return map
  }, [candles])

  // stable tooltip handler
  const handleCrosshairMove = useCallback(
    (param: MouseEventParams<Time>, colors: { chart1: string; chart2: string; chart3: string; chart4: string }) => {
      const tooltip = tooltipRef.current
      const container = containerRef.current
      if (!tooltip || !container) return

      if (!param.time || !param.point || param.point.x < 0 || param.point.y < 0) {
        tooltip.style.display = "none"
        return
      }

      const dateKey = String(param.time)
      const ohlc = ohlcMap.get(dateKey) ?? null
      const ind = indicatorMap.get(dateKey)

      tooltip.innerHTML = buildTooltipHtml(
        ohlc,
        ind?.rsi ?? null,
        ind?.macd ?? null,
        ind?.signal ?? null,
        ind?.histogram ?? null,
        colors
      )

      // position tooltip
      const rect = container.getBoundingClientRect()
      let left = param.point.x + 16
      let top = param.point.y - 16
      if (left + 180 > rect.width) left = param.point.x - 196
      if (top < 0) top = 4
      tooltip.style.left = `${left}px`
      tooltip.style.top = `${top}px`
      tooltip.style.display = "block"
    },
    [ohlcMap, indicatorMap]
  )

  useEffect(() => {
    const container = containerRef.current
    if (!container || candles.length === 0) return

    const colors = resolveAllColors()
    const themeOpts = buildLwcThemeOptions(colors)

    const chart = createChart(container, {
      ...themeOpts,
      autoSize: true,
    })
    chartRef.current = chart

    /* ── pane 0: candlestick ──────────────────────────── */

    const candleSeries = chart.addSeries(CandlestickSeries, {
      upColor: colors.chart2,
      downColor: colors.chart3,
      borderUpColor: colors.chart2,
      borderDownColor: colors.chart3,
      wickUpColor: colors.chart2,
      wickDownColor: colors.chart3,
    })
    candleSeries.setData(toCandlestickData(candles))

    /* ── pane 1: RSI ──────────────────────────────────── */

    const rsiSeries = chart.addSeries(LineSeries, {
      color: colors.chart4,
      lineWidth: 2,
      priceScaleId: "rsi",
      lastValueVisible: false,
      priceLineVisible: false,
    }, 1)
    rsiSeries.setData(
      toLineSeriesData(indicators.map((d) => ({ date: d.date, value: d.rsi })))
    )

    // RSI reference lines
    const rsiLineOpts = { lineWidth: 1 as const, lineStyle: LineStyle.Dashed, axisLabelVisible: false }
    rsiSeries.createPriceLine({ price: 70, color: colors.chart3, title: "70", ...rsiLineOpts })
    rsiSeries.createPriceLine({ price: 50, color: colors.mutedForeground, title: "", ...rsiLineOpts })
    rsiSeries.createPriceLine({ price: 30, color: colors.chart2, title: "30", ...rsiLineOpts })

    // fix RSI scale to 0–100
    chart.priceScale("rsi", 1).applyOptions({
      autoScale: false,
      scaleMargins: { top: 0.05, bottom: 0.05 },
    })

    /* ── pane 2: MACD ─────────────────────────────────── */

    const histSeries = chart.addSeries(HistogramSeries, {
      priceScaleId: "macd",
      lastValueVisible: false,
      priceLineVisible: false,
    }, 2)
    histSeries.setData(
      toHistogramSeriesData(
        indicators.map((d) => ({ date: d.date, value: d.histogram })),
        colors.chart2,
        colors.chart3
      )
    )

    const macdLineSeries = chart.addSeries(LineSeries, {
      color: colors.chart1,
      lineWidth: 2,
      priceScaleId: "macd",
      lastValueVisible: false,
      priceLineVisible: false,
    }, 2)
    macdLineSeries.setData(
      toLineSeriesData(indicators.map((d) => ({ date: d.date, value: d.macd })))
    )

    const signalLineSeries = chart.addSeries(LineSeries, {
      color: colors.chart3,
      lineWidth: 2,
      lineStyle: LineStyle.Dashed,
      priceScaleId: "macd",
      lastValueVisible: false,
      priceLineVisible: false,
    }, 2)
    signalLineSeries.setData(
      toLineSeriesData(indicators.map((d) => ({ date: d.date, value: d.signal })))
    )

    // zero reference for MACD
    histSeries.createPriceLine({
      price: 0,
      color: colors.mutedForeground,
      lineWidth: 1,
      lineStyle: LineStyle.Solid,
      axisLabelVisible: false,
      title: "",
    })

    /* ── pane heights: 60% candles, 20% RSI, 20% MACD ── */

    applyPaneHeights(chart, container.clientHeight)

    /* ── fit content ──────────────────────────────────── */

    chart.timeScale().fitContent()

    /* ── crosshair tooltip ────────────────────────────── */

    chart.subscribeCrosshairMove((param) =>
      handleCrosshairMove(param, colors)
    )

    /* ── resize: recompute pane pixel heights ─────────── */

    const ro = new ResizeObserver((entries) => {
      const { height } = entries[0].contentRect
      applyPaneHeights(chart, height)
    })
    ro.observe(container)

    return () => {
      ro.disconnect()
      chart.remove()
      chartRef.current = null
    }
  }, [candles, indicators, handleCrosshairMove])

  return (
    <Card className="overflow-hidden">
      <CardContent className="flex flex-col gap-0 p-0">
        {/* header */}
        <div className="flex items-center justify-between px-4 py-3">
          <span className="text-xs font-medium text-muted-foreground">
            {INTERVAL_LABELS[interval]} · {data.currency}
          </span>
          <span className="text-[10px] text-muted-foreground">
            {candles.length} candles
          </span>
        </div>

        {/* chart */}
        <div className="relative px-1 pb-1">
          <div ref={containerRef} className="h-[28rem] w-full" />

          {/* tooltip overlay */}
          <div
            ref={tooltipRef}
            className="pointer-events-none absolute z-50 hidden rounded-lg border border-border/50 bg-background px-3 py-2 text-xs shadow-xl"
            style={{ fontFamily: "var(--font-mono)" }}
          />
        </div>
      </CardContent>
    </Card>
  )
}
