"use client"

import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"
import {
  formatCurrency,
  formatRelativeTime,
} from "@/lib/formatters"

// coverage is a rate, not a signed change — never prefix with "+"
function formatCoverage(value: number): string {
  const clamped = Math.max(0, Math.min(1, value))
  return `${(clamped * 100).toFixed(1)}%`
}
import type {
  NewsRadarSourceStatus,
  PortfolioNewsSummary,
} from "@/types"

interface NewsRadarSummaryProps {
  summary: PortfolioNewsSummary
  asOf: string
  sourceStatus: NewsRadarSourceStatus
  notes: string[]
  pricesStaleDays: number | null
  baseCurrency?: string
}

const PLACEHOLDER = "—"

function sentimentBadgeVariant(
  label: string
): "secondary" | "destructive" | "outline" {
  if (label === "negative") return "destructive"
  if (label === "positive") return "secondary"
  return "outline"
}

function sourceStatusBadge(status: NewsRadarSourceStatus) {
  if (status === "unavailable") {
    return (
      <Badge variant="destructive">
        Live source unavailable
      </Badge>
    )
  }
  if (status === "degraded") {
    return (
      <Badge variant="outline" className="text-amber-500">
        Partial data
      </Badge>
    )
  }
  return null
}

export function NewsRadarSummary({
  summary,
  asOf,
  sourceStatus,
  notes,
  pricesStaleDays,
  baseCurrency = "USD",
}: NewsRadarSummaryProps) {
  const portfolioValueNumber = parseFloat(summary.portfolio_value)

  // when the live source is unavailable the numeric fields are structurally
  // zero — rendering them as "0.00%" / "0/X tracked" would imply observation
  // when there is none. dash them out and let the red badge + empty state
  // carry the narrative.
  const isUnavailable = sourceStatus === "unavailable"

  // backend emits a precise stale-prices note ("exposure ranking uses market
  // prices up to N trading day(s) old (OHLCV cache is not fresh)") AND the
  // structured `prices_stale_days` field. when the dedicated UI section
  // renders that explanation, the backend note becomes a duplicate — drop it
  // from the notes list to keep a single source of truth.
  const filteredNotes =
    pricesStaleDays !== null
      ? notes.filter(
          (note) => !note.startsWith("exposure ranking uses market prices up to")
        )
      : notes

  const trackedLabel = isUnavailable
    ? PLACEHOLDER
    : summary.tracked_positions === summary.total_positions
      ? `${summary.positions_with_news}/${summary.total_positions} positions`
      : `${summary.positions_with_news}/${summary.tracked_positions} tracked (of ${summary.total_positions})`

  return (
    <Card>
      <CardHeader className="flex flex-row items-start justify-between gap-2">
        <div className="flex flex-col gap-1">
          <CardTitle className="text-base">Portfolio summary</CardTitle>
          <p className="text-xs text-muted-foreground">
            Updated {formatRelativeTime(asOf)}
          </p>
        </div>
        {sourceStatusBadge(sourceStatus)}
      </CardHeader>

      <CardContent className="grid grid-cols-2 gap-4 sm:grid-cols-4">
        <div className="flex flex-col gap-1">
          <p className="text-xs text-muted-foreground">News coverage</p>
          <p className="font-mono text-sm">
            {isUnavailable ? PLACEHOLDER : formatCoverage(summary.coverage_pct)}
          </p>
          <p className="text-xs text-muted-foreground">{trackedLabel}</p>
        </div>

        <div className="flex flex-col gap-1">
          <p className="text-xs text-muted-foreground">Weighted sentiment</p>
          <p className="font-mono text-sm">
            {isUnavailable ? PLACEHOLDER : summary.weighted_sentiment.toFixed(3)}
          </p>
          {isUnavailable ? (
            <p className="text-xs text-muted-foreground">not available</p>
          ) : (
            <Badge
              variant={sentimentBadgeVariant(summary.weighted_sentiment_label)}
              className="w-fit"
            >
              {summary.weighted_sentiment_label}
            </Badge>
          )}
        </div>

        <div className="flex flex-col gap-1">
          <p className="text-xs text-muted-foreground">Most impacted sector</p>
          <p className="text-sm font-medium">
            {isUnavailable
              ? PLACEHOLDER
              : summary.most_impacted_sector ?? PLACEHOLDER}
          </p>
          {!isUnavailable && summary.most_impacted_sector_score !== null && (
            <p className="font-mono text-xs text-muted-foreground">
              {summary.most_impacted_sector_score.toFixed(3)}
            </p>
          )}
        </div>

        <div className="flex flex-col gap-1">
          <p className="text-xs text-muted-foreground">Portfolio value</p>
          <p className="font-mono text-sm">
            {formatCurrency(portfolioValueNumber, baseCurrency)}
          </p>
        </div>
      </CardContent>

      {pricesStaleDays !== null && (
        <CardContent className="pt-0">
          <p className="text-xs text-amber-500">
            Exposure ranking uses market prices up to {pricesStaleDays} trading
            day{pricesStaleDays === 1 ? "" : "s"} old. The portfolio value
            itself is independent of this and reflects the latest stored prices.
          </p>
        </CardContent>
      )}

      {filteredNotes.length > 0 && (
        <CardContent className="pt-0">
          <ul className="list-disc space-y-1 pl-4 text-xs text-muted-foreground">
            {filteredNotes.map((note, idx) => (
              <li key={idx}>{note}</li>
            ))}
          </ul>
        </CardContent>
      )}
    </Card>
  )
}
