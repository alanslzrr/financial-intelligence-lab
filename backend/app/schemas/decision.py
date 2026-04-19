"""schemas for the llm decision orchestration endpoint.

four blocks on top of the rebalancing output:
bias gate, timing, devil's advocate, final decision report.
"""
from __future__ import annotations

from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.rebalancing import RebalancingResponse


BiasType = Literal[
    "overfitting",
    "confirmation",
    "coverage_bias",
    "insufficient_history",
    "lookahead",
    "downside_risk",
    "unsupported_signal",
]

TimingChoice = Literal["Buy", "Hold", "Sell", "Avoid"] # this is the choice of the timing decision
Confidence = Literal["High", "Medium", "Low"] # this is the confidence of the timing decision
Severity = Literal["high", "medium", "low"]
LLMStatus = Literal["ok", "unavailable"] # this is the status of the llm
RecommendedAction = Literal["execute", "review", "reject"] # this is the recommended action of the decision orchestration


class BiasFlag(BaseModel): 
    ticker: str
    reason: str
    bias_type: BiasType


class BiasGateResult(BaseModel):
    flags: list[BiasFlag] = Field(default_factory=list) 
    summary: str
    llm_status: LLMStatus = "ok"


class TimingDecision(BaseModel):
    ticker: str
    decision: TimingChoice               # final call, after guardrail validation
    confidence: Confidence
    justification: str
    llm_decision: TimingChoice           # what the LLM picked before validation
    allowed_set: list[TimingChoice]      # decisions permitted by guardrails
    guardrail_triggered: bool            # true when the llm pick was vetoed
    guardrail_reasons: list[str] = Field(default_factory=list)
    key_drivers: list[str] = Field(default_factory=list)
    caveats: list[str] = Field(default_factory=list)


class TimingResult(BaseModel): # this class is the result of the timing decision
    decisions: list[TimingDecision] = Field(default_factory=list)
    llm_status: LLMStatus = "ok"


class Challenge(BaseModel):
    ticker: str
    issue: str
    severity: Severity
    headline_context: str | None = None
    recommended_adjustment: float | None = None


class SectorRisk(BaseModel): # this class is the list of sector risks of the portfolio
    sector: str | None = None
    text: str
    severity: Severity


class DevilsAdvocateResult(BaseModel):
    challenges: list[Challenge] = Field(default_factory=list) 
    sector_risks: list[SectorRisk] = Field(default_factory=list)
    llm_status: LLMStatus = "ok"


class ExcludedTicker(BaseModel): # this class is the list of tickers that were excluded from the portfolio
    ticker: str
    reason: str


class WeightSummaryItem(BaseModel): # this class is the summary of the weights of the portfolio
    ticker: str
    weight: float
    confidence: Confidence


class FinalDecisionReport(BaseModel): # this class is the final report of the decision orchestration
    portfolio_rationale: str
    recommended_action: RecommendedAction
    signals_used: list[str] = Field(default_factory=list)
    bias_controls_applied: list[str] = Field(default_factory=list) 
    excluded_tickers: list[ExcludedTicker] = Field(default_factory=list)
    weight_summary: list[WeightSummaryItem] = Field(default_factory=list)
    mean_confidence: float
    llm_status: LLMStatus = "ok"


class DecisionExplainResponse(BaseModel):
    portfolio_id: UUID
    rebalancing: RebalancingResponse
    bias_gate: BiasGateResult
    timing: TimingResult
    devils_advocate: DevilsAdvocateResult
    final_report: FinalDecisionReport
