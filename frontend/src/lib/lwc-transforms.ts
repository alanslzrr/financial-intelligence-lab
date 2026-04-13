import type { CandlestickData, LineData, HistogramData, Time } from "lightweight-charts"
import type { PriceForecast } from "@/types"

/**
 * Normalize date strings to "YYYY-MM-DD" format required by lightweight-charts.
 * Handles:
 *  - ISO timestamps ("2024-06-15T00:00:00Z" → "2024-06-15")
 *  - YYYY-MM-DD (passthrough)
 *  - YYYY-MM monthly ("2024-06" → "2024-06-01")
 */
export function normalizeDate(dateStr: string): string {
  // Monthly format: exactly "YYYY-MM"
  if (/^\d{4}-\d{2}$/.test(dateStr)) return `${dateStr}-01`
  // ISO timestamp: take the date part
  if (dateStr.includes("T")) return dateStr.slice(0, 10)
  // Already YYYY-MM-DD
  return dateStr
}

export function toCandlestickData(
  rows: Array<{ date: string; open: number; high: number; low: number; close: number }>
): CandlestickData[] {
  return rows.map((r) => ({
    time: normalizeDate(r.date) as Time,
    open: r.open,
    high: r.high,
    low: r.low,
    close: r.close,
  }))
}

export function toLineSeriesData(
  points: Array<{ date: string; value: number | null }>
): LineData[] {
  return points
    .filter((p): p is { date: string; value: number } => p.value !== null)
    .map((p) => ({
      time: normalizeDate(p.date) as Time,
      value: p.value,
    }))
}

export function toHistogramSeriesData(
  points: Array<{ date: string; value: number | null }>,
  upColor: string,
  downColor: string
): HistogramData[] {
  return points
    .filter((p): p is { date: string; value: number } => p.value !== null)
    .map((p) => ({
      time: normalizeDate(p.date) as Time,
      value: p.value,
      color: p.value >= 0 ? upColor : downColor,
    }))
}

export function toForecastSeriesData(forecasts: PriceForecast[]): {
  predicted: LineData[]
  upper: LineData[]
  lower: LineData[]
} {
  const predicted: LineData[] = []
  const upper: LineData[] = []
  const lower: LineData[] = []

  for (const f of forecasts) {
    const time = normalizeDate(f.date) as Time
    predicted.push({ time, value: f.predicted_price })
    if (f.confidence_upper !== null) upper.push({ time, value: f.confidence_upper })
    if (f.confidence_lower !== null) lower.push({ time, value: f.confidence_lower })
  }

  return { predicted, upper, lower }
}
