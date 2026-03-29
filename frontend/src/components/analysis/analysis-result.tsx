import type { AnalysisResponse, TechnicalIndicators } from "@/types"
import {
  Card,
  CardHeader,
  CardTitle,
  CardContent,
} from "@/components/ui/card"

interface AnalysisResultProps {
  analysis: AnalysisResponse
}

function isTechnicalIndicators(
  value: unknown
): value is TechnicalIndicators {
  return (
    typeof value === "object" &&
    value !== null &&
    ("rsi" in value || "trend" in value || "volatility" in value)
  )
}

function num(v: unknown): number {
  return typeof v === "number" ? v : Number(v)
}

function fmtPrice(v: unknown): string {
  return num(v).toLocaleString(undefined, {
    minimumFractionDigits: 2,
    maximumFractionDigits: 4,
  })
}

function IndicatorGrid({
  indicators,
}: {
  indicators: TechnicalIndicators
}) {
  const rows: Array<{ label: string; value: string }> = []

  if (indicators.current_price != null) {
    rows.push({
      label: "Current Price",
      value: num(indicators.current_price).toLocaleString(undefined, {
        minimumFractionDigits: 2,
        maximumFractionDigits: 6,
      }),
    })
  }

  if (indicators.rsi != null) {
    rows.push({ label: "RSI", value: num(indicators.rsi).toFixed(2) })
  }

  if (indicators.volatility != null) {
    rows.push({
      label: "Volatility",
      value: (num(indicators.volatility) * 100).toFixed(2) + "%",
    })
  }

  if (indicators.price_change_30d != null) {
    rows.push({
      label: "30d Change",
      value: (num(indicators.price_change_30d) * 100).toFixed(2) + "%",
    })
  }

  rows.push({ label: "Trend", value: indicators.trend })

  if (indicators.macd) {
    rows.push(
      { label: "MACD", value: num(indicators.macd.macd).toFixed(4) },
      { label: "MACD Signal", value: num(indicators.macd.signal).toFixed(4) },
      { label: "MACD Histogram", value: num(indicators.macd.histogram).toFixed(4) }
    )
  }

  if (indicators.bollinger_bands) {
    rows.push(
      { label: "BB Upper", value: fmtPrice(indicators.bollinger_bands.upper) },
      { label: "BB Middle", value: fmtPrice(indicators.bollinger_bands.middle) },
      { label: "BB Lower", value: fmtPrice(indicators.bollinger_bands.lower) }
    )
  }

  for (const [key, val] of Object.entries(indicators.moving_averages ?? {})) {
    rows.push({
      label: `MA ${key}`,
      value: val != null ? fmtPrice(val) : "N/A",
    })
  }

  if (rows.length === 0) return null

  return (
    <div className="flex flex-col gap-2">
      <p className="text-xs font-medium text-muted-foreground uppercase tracking-wide">
        Technical Indicators
      </p>
      <div className="grid grid-cols-2 gap-x-6 gap-y-2 sm:grid-cols-3">
        {rows.map(({ label, value }) => (
          <div key={label} className="flex flex-col gap-0.5">
            <span className="text-xs text-muted-foreground">{label}</span>
            <span className="font-mono text-sm font-medium">{value}</span>
          </div>
        ))}
      </div>
    </div>
  )
}

export function AnalysisResult({ analysis }: AnalysisResultProps) {
  const indicators = isTechnicalIndicators(analysis.technical_indicators)
    ? analysis.technical_indicators
    : null

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-sm font-medium">Analysis Result</CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-4">
        {/* Prose analysis text */}
        <div className="text-sm text-foreground leading-relaxed whitespace-pre-wrap">
          {analysis.analysis_text}
        </div>

        {indicators && <IndicatorGrid indicators={indicators} />}
      </CardContent>
    </Card>
  )
}
