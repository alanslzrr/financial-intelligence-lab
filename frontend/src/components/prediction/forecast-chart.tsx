"use client"

import { useEffect, useRef, useMemo } from "react"
import {
  createChart,
  AreaSeries,
  LineSeries,
  LineStyle,
  type IChartApi,
} from "lightweight-charts"
import type { PriceForecast } from "@/types"
import { resolveColors, buildLwcThemeOptions } from "@/lib/lwc-theme"
import { toForecastSeriesData } from "@/lib/lwc-transforms"

interface ForecastChartProps {
  forecasts: PriceForecast[]
  symbol: string
  currentPrice?: number | null
}

export function ForecastChart({ forecasts, symbol, currentPrice }: ForecastChartProps) {
  const containerRef = useRef<HTMLDivElement>(null)
  const chartRef = useRef<IChartApi | null>(null)

  const { predicted, upper, lower } = useMemo(
    () => toForecastSeriesData(forecasts),
    [forecasts]
  )

  const hasConfidence = upper.length > 0 && lower.length > 0

  useEffect(() => {
    const container = containerRef.current
    if (!container) return

    const colors = resolveColors()
    const themeOpts = buildLwcThemeOptions(colors)

    const chart = createChart(container, {
      ...themeOpts,
      autoSize: true,
      localization: {
        priceFormatter: (price: number) => `$${price.toFixed(2)}`,
      },
    })
    chartRef.current = chart

    // predicted price area — derive gradient from the resolved chart1 rgb value
    const rgbMatch = colors.chart1.match(/(\d+),\s*(\d+),\s*(\d+)/)
    const [cr, cg, cb] = rgbMatch ? [rgbMatch[1], rgbMatch[2], rgbMatch[3]] : ["41", "98", "255"]
    const areaSeries = chart.addSeries(AreaSeries, {
      lineColor: colors.chart1,
      topColor: `rgba(${cr}, ${cg}, ${cb}, 0.25)`,
      bottomColor: `rgba(${cr}, ${cg}, ${cb}, 0)`,
      lineWidth: 2,
    })
    areaSeries.setData(predicted)

    // current price reference line
    if (currentPrice != null) {
      areaSeries.createPriceLine({
        price: currentPrice,
        color: colors.mutedForeground,
        lineWidth: 1,
        lineStyle: LineStyle.Dashed,
        axisLabelVisible: true,
        title: `${symbol} $${currentPrice.toFixed(2)}`,
      })
    }

    // confidence bounds
    if (hasConfidence) {
      const upperSeries = chart.addSeries(LineSeries, {
        color: colors.mutedForeground,
        lineWidth: 1,
        lineStyle: LineStyle.Dashed,
        crosshairMarkerVisible: false,
        priceLineVisible: false,
        lastValueVisible: false,
      })
      upperSeries.setData(upper)

      const lowerSeries = chart.addSeries(LineSeries, {
        color: colors.mutedForeground,
        lineWidth: 1,
        lineStyle: LineStyle.Dashed,
        crosshairMarkerVisible: false,
        priceLineVisible: false,
        lastValueVisible: false,
      })
      lowerSeries.setData(lower)
    }

    chart.timeScale().fitContent()

    return () => {
      chart.remove()
      chartRef.current = null
    }
  }, [predicted, upper, lower, hasConfidence, currentPrice, symbol])

  return (
    <div
      ref={containerRef}
      className="h-80 w-full"
    />
  )
}
