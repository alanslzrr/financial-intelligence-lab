// types for the opportunity scout.
// these mirror the pydantic schemas in backend/app/schemas/opportunity.py.

export type UniverseKind = "SP52" | "SECTOR" | "PORTFOLIO" | "MANUAL"
export type RiskProfile = "CONSERVATIVE" | "MODERATE" | "AGGRESSIVE"
export type OpportunityDecision =
  | "BUY_CANDIDATE"
  | "WATCH"
  | "AVOID"
  | "INSUFFICIENT_CONVICTION"

import type { LLMStatus } from "./decision"

// -----------------------------------------------------------------------
// request payloads
// -----------------------------------------------------------------------

export interface ScoutRequest {
  universe_kind: UniverseKind
  risk_profile: RiskProfile

  // universe-specific fields, only relevant for the matching kind
  sector?: string | null
  portfolio_id?: string | null
  tickers?: string[] | null

  // signal toggles
  use_sentiment: boolean
  use_prediction: boolean
  use_fundamentals: boolean
  use_news: boolean
}

export interface AskOpportunityRequest {
  question: string
}

// -----------------------------------------------------------------------
// response payloads
// -----------------------------------------------------------------------

export interface ScoreBreakdown {
  technical: number
  prediction: number
  sentiment: number
  fundamental: number
  news: number
  risk: number
  freshness_penalty: number
  profile_adjustment: number
}

export interface TickerHeadline {
  title: string
  url: string
  source: string
  sentiment_score: number
  sentiment_label: string
  published_at: string | null
}

export interface TickerSnapshot {
  symbol: string
  sector: string | null
  as_of: string | null

  current_price: number | null
  return_5d: number | null
  return_20d: number | null
  return_60d: number | null

  rsi_14: number | null
  macd: number | null
  macd_signal: number | null
  macd_histogram: number | null

  volatility_annualized: number | null
  max_drawdown: number | null
  sharpe_annualized: number | null
  beta: number | null

  predicted_return_5d: number | null
  prediction_confidence: number | null
  prediction_source: string | null

  sentiment_score: number | null
  sentiment_label: string | null
  sentiment_source: string | null
  news_count: number
  headlines: TickerHeadline[]

  pe_ratio: number | null
  forward_pe: number | null
  eps: number | null
  dividend_yield: number | null
  market_cap: number | null

  data_coverage_days: number
  freshness_days: number | null
}

export interface OpportunityReasoning {
  headline: string | null
  overview: string | null
  technical_thesis: string | null
  fundamental_thesis: string | null
  prediction_signal: string | null
  sentiment_context: string | null
  risk_caveats: string | null
  why_ranked_here: string | null
  invalidation: string | null

  drivers: string[]
  risks: string[]
  signals_used: string[]
}

export interface Opportunity {
  id: string
  run_id: string
  rank: number
  symbol: string
  sector: string | null

  decision: OpportunityDecision
  confidence: number
  opportunity_score: number
  expected_return_proxy: number | null

  scores: ScoreBreakdown
  snapshot: TickerSnapshot
  reasoning: OpportunityReasoning

  created_at: string
}

export interface ScoutRunSummary {
  universe_kind: UniverseKind
  universe_label: string | null
  risk_profile: RiskProfile

  use_sentiment: boolean
  use_prediction: boolean
  use_fundamentals: boolean
  use_news: boolean

  universe_size: number
  evaluated_count: number
  shortlist_count: number
  degraded_count: number
  excluded_count: number

  // ISO date string ("YYYY-MM-DD"), not a datetime — render as-is.
  data_as_of: string | null
  llm_status: LLMStatus
  summary_text: string | null
}

export interface ScoutRun {
  id: string
  user_id: string
  portfolio_id: string | null
  created_at: string

  summary: ScoutRunSummary
  opportunities: Opportunity[]
}

export interface OpportunityQuestion {
  id: string
  opportunity_id: string
  question: string
  answer: string
  llm_status: LLMStatus
  created_at: string
}

export interface UniverseMeta {
  sp52_size: number
  sp52_tickers: string[]
  sectors: string[]
}
