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
