export interface NewsRadarItem {
  headline: string
  source: string
  url: string
  published_at: string
  ticker: string | null
  sector: string | null
  mentioned_symbols: string[]
  sentiment_score: number
  sentiment_label: string
  sentiment_confidence: number
  relevance_score: number
  exposure_weight: number
  tags: string[]
}

// I keep both tracked and total counts because the backend may cap how much of
// a large portfolio it actively scans, and the UI needs to show that honestly.
export interface PortfolioNewsSummary {
  portfolio_value: string
  total_positions: number
  tracked_positions: number
  positions_with_news: number
  coverage_pct: number
  weighted_sentiment: number
  weighted_sentiment_label: string
  most_impacted_sector: string | null
  most_impacted_sector_score: number | null
}

// I split "degraded" from "unavailable" so the UI can tell "partial live
// data" from "the provider did not work at all".
export type NewsRadarSourceStatus = "ok" | "degraded" | "unavailable"

export interface PortfolioNewsRadarResponse {
  portfolio_id: string
  as_of: string
  summary: PortfolioNewsSummary
  top_alerts: NewsRadarItem[]
  direct_ticker_news: NewsRadarItem[]
  sector_news: NewsRadarItem[]
  source_status: NewsRadarSourceStatus
  degraded: boolean
  notes: string[]
  prices_stale_days: number | null
}
