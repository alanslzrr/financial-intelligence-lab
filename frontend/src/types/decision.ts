export type BiasType =
  | "overfitting"
  | "confirmation"
  | "coverage_bias"
  | "insufficient_history"
  | "lookahead"
  | "downside_risk"
  | "unsupported_signal"

export type TimingChoice = "Buy" | "Hold" | "Sell" | "Avoid"
export type Confidence = "High" | "Medium" | "Low"
export type Severity = "high" | "medium" | "low"
export type LLMStatus = "ok" | "unavailable"
export type RecommendedAction = "execute" | "review" | "reject"

export interface BiasFlag {
  ticker: string
  reason: string
  bias_type: BiasType
}

export interface BiasGateResult {
  flags: BiasFlag[]
  summary: string
  llm_status: LLMStatus
}

export interface TimingDecision {
  ticker: string
  decision: TimingChoice
  confidence: Confidence
  justification: string
  llm_decision: TimingChoice
  allowed_set: TimingChoice[]
  guardrail_triggered: boolean
  guardrail_reasons: string[]
  key_drivers: string[]
  caveats: string[]
}

export interface TimingResult {
  decisions: TimingDecision[]
  llm_status: LLMStatus
}

export interface Challenge {
  ticker: string
  issue: string
  severity: Severity
  headline_context: string | null
  recommended_adjustment: number | null
}

export interface SectorRisk {
  sector: string | null
  text: string
  severity: Severity
}

export interface DevilsAdvocateResult {
  challenges: Challenge[]
  sector_risks: SectorRisk[]
  llm_status: LLMStatus
}

export interface ExcludedTicker {
  ticker: string
  reason: string
}

export interface WeightSummaryItem {
  ticker: string
  weight: number
  confidence: Confidence
}

export interface FinalDecisionReport {
  portfolio_rationale: string
  recommended_action: RecommendedAction
  signals_used: string[]
  bias_controls_applied: string[]
  excluded_tickers: ExcludedTicker[]
  weight_summary: WeightSummaryItem[]
  mean_confidence: number
  llm_status: LLMStatus
}

import type { RebalancingResponse } from "./rebalancing"

export interface DecisionExplainResponse {
  portfolio_id: string
  rebalancing: RebalancingResponse
  bias_gate: BiasGateResult
  timing: TimingResult
  devils_advocate: DevilsAdvocateResult
  final_report: FinalDecisionReport
}
