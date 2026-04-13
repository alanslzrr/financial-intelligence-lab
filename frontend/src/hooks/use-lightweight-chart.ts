"use client"

import { useEffect, useRef, type RefObject } from "react"
import { createChart, type IChartApi, type DeepPartial, type ChartOptions } from "lightweight-charts"

export function useLightweightChart(
  containerRef: RefObject<HTMLDivElement | null>,
  options: DeepPartial<ChartOptions> = {}
): IChartApi | null {
  const chartRef = useRef<IChartApi | null>(null)

  useEffect(() => {
    const container = containerRef.current
    if (!container) return

    const chart = createChart(container, {
      width: container.clientWidth,
      height: container.clientHeight,
      ...options,
    })
    chartRef.current = chart

    const ro = new ResizeObserver((entries) => {
      const entry = entries[0]
      if (entry) {
        const { width, height } = entry.contentRect
        chart.applyOptions({ width, height })
      }
    })
    ro.observe(container)

    return () => {
      ro.disconnect()
      chart.remove()
      chartRef.current = null
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps -- options identity changes each render; lifecycle managed by container ref
  }, [containerRef])

  return chartRef.current
}
