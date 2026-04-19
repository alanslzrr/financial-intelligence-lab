"""deterministic scoring, risk-profile weighting and shortlist selection.

the idea is to get from a list of TickerFeatures to a ranked list of
OpportunityCandidate objects without ever calling the llm. the llm
layer comes later, on the shortlist only.

we keep every component on a bounded scale:
    - technical:   [-1, 1]  momentum blend (returns, rsi, macd histogram)
    - prediction:  [-1, 1]  tanh(predicted_return_5d * scale) * confidence
    - sentiment:   [-1, 1]  already normalized upstream
    - fundamental: [-1, 1]  value + profitability blend
    - news:        [-1, 1]  mean headline sentiment, weighted by recency
    - risk:        [-1, 1]  positive means "good risk profile", negative means "risky"
    - freshness_penalty: [0, +inf)  small subtraction for stale data

the final opportunity_score is a weighted sum in roughly [-1, 1]. on
top of the score we apply two layers of rules:
    - hard vetos push a ticker straight to AVOID (extreme drawdown,
      runaway beta, deeply negative score).
    - directional guardrails downgrade a BUY_CANDIDATE to WATCH when
      the 5d forecast is negative, rsi is overbought with a weak
      forecast, sharpe is negative with a real drawdown, drawdown hits
      the per-profile severe floor, or we only have a thin history.
the guardrail thresholds live on ProfileWeights so each risk regime
gets its own tolerance without touching the rest of the scorer.
"""
from __future__ import annotations

import logging
import math
from dataclasses import dataclass, field
from typing import Optional

from app.models.opportunity import OpportunityDecision, RiskProfile
from app.services.opportunity.features import TickerFeatures


logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# weighting regimes per risk profile
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ProfileWeights:
    """component weights used in the final linear combination.

    we also carry a few thresholds that are not weights: they decide when
    a ticker is good enough to become BUY_CANDIDATE, and when direction /
    risk guardrails kick in. keeping them on the profile makes it easy to
    tweak one regime without touching the others.
    """

    technical: float
    prediction: float
    sentiment: float
    fundamental: float
    news: float
    risk: float

    # cutoffs for the decision ladder
    buy_score_min: float
    watch_score_min: float
    freshness_max_days: int       # older than this we hard penalize

    # directional guardrails
    # RSI at or above this level with non-positive forecast degrades a buy
    # to watch. aggressive profiles tolerate more heat than conservative.
    rsi_overbought: float

    # max drawdown thresholds
    # severe: on its own it degrades a buy to watch.
    # extreme (severe - 0.10): hard-vetos to AVOID regardless of score.
    max_drawdown_severe: float
    beta_cap: float               # |beta| above this + 1.0 forces AVOID

    def total(self) -> float:
        return (
            self.technical
            + self.prediction
            + self.sentiment
            + self.fundamental
            + self.news
            + self.risk
        )


# conservative: penalizes risk heavily, values sentiment/news and fundamentals,
# requires stronger confirmation across signals to call something a buy.
CONSERVATIVE = ProfileWeights(
    technical=0.18,
    prediction=0.15,
    sentiment=0.15,
    fundamental=0.22,
    news=0.10,
    risk=0.20,
    buy_score_min=0.25,
    watch_score_min=0.05,
    freshness_max_days=5,
    rsi_overbought=75.0,
    max_drawdown_severe=-0.35,
    beta_cap=1.2,
)

# moderate: balanced mix, no single signal dominates.
MODERATE = ProfileWeights(
    technical=0.22,
    prediction=0.20,
    sentiment=0.15,
    fundamental=0.17,
    news=0.10,
    risk=0.16,
    buy_score_min=0.18,
    watch_score_min=0.0,
    freshness_max_days=7,
    rsi_overbought=80.0,
    max_drawdown_severe=-0.45,
    beta_cap=1.8,
)

# aggressive: leans on momentum and prediction, more tolerant with volatility,
# but we still keep guardrails so nothing crazy makes the shortlist.
AGGRESSIVE = ProfileWeights(
    technical=0.30,
    prediction=0.27,
    sentiment=0.13,
    fundamental=0.10,
    news=0.12,
    risk=0.08,
    buy_score_min=0.12,
    watch_score_min=-0.05,
    freshness_max_days=10,
    rsi_overbought=85.0,
    max_drawdown_severe=-0.55,
    beta_cap=2.5,
)


PROFILE_REGISTRY: dict[RiskProfile, ProfileWeights] = {
    RiskProfile.CONSERVATIVE: CONSERVATIVE,
    RiskProfile.MODERATE: MODERATE,
    RiskProfile.AGGRESSIVE: AGGRESSIVE,
}


# ---------------------------------------------------------------------------
# candidate object produced by the scorer
# ---------------------------------------------------------------------------


@dataclass
class OpportunityCandidate:
    """a feature set after scoring; the orchestrator persists these in order."""

    features: TickerFeatures

    technical: float = 0.0
    prediction: float = 0.0
    sentiment: float = 0.0
    fundamental: float = 0.0
    news: float = 0.0
    risk: float = 0.0
    freshness_penalty: float = 0.0
    profile_adjustment: float = 0.0

    opportunity_score: float = 0.0
    confidence: float = 0.0
    decision: OpportunityDecision = OpportunityDecision.INSUFFICIENT_CONVICTION

    drivers: list[str] = field(default_factory=list)
    risks: list[str] = field(default_factory=list)
    signals_used: list[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# main scorer
# ---------------------------------------------------------------------------


class OpportunityScorer:
    """turns features into ranked candidates.

    the scorer never calls the network. it reads what the feature builder
    produced and nothing else, so it is deterministic and easy to test.
    """

    # hard cap on the shortlist size. the user does not pick this number;
    # we stop adding candidates once the quality bar is not met.
    DEFAULT_SHORTLIST_CAP = 10
    MIN_SHORTLIST = 3  # if we have fewer buys than this we fill with watch

    def __init__(
        self,
        risk_profile: RiskProfile,
        *,
        use_sentiment: bool,
        use_prediction: bool,
        use_fundamentals: bool,
        use_news: bool,
    ) -> None:
        self.risk_profile = risk_profile
        self.weights = PROFILE_REGISTRY[risk_profile]
        self.use_sentiment = use_sentiment
        self.use_prediction = use_prediction
        self.use_fundamentals = use_fundamentals
        self.use_news = use_news

    # public api ----------------------------------------------------------
    def score_universe(self, features: list[TickerFeatures]) -> list[OpportunityCandidate]:
        """score every feature set and return them ranked, best first.

        dropped tickers (no usable history) are excluded from the output.
        """
        scored: list[OpportunityCandidate] = []
        for feat in features:
            if feat.dropped:
                continue
            scored.append(self._score_one(feat))

        scored.sort(key=lambda c: c.opportunity_score, reverse=True)
        return scored

    def pick_shortlist(
        self,
        ranked: list[OpportunityCandidate],
        *,
        cap: int | None = None,
    ) -> list[OpportunityCandidate]:
        """keeps only the candidates that cleared the quality bar.

        if too few candidates clear the BUY bar we top up with WATCH items,
        up to MIN_SHORTLIST. we never pad with AVOID or INSUFFICIENT just
        to hit a number — the user sees fewer items, on purpose.
        """
        limit = cap or self.DEFAULT_SHORTLIST_CAP

        buys = [c for c in ranked if c.decision == OpportunityDecision.BUY_CANDIDATE]
        watches = [c for c in ranked if c.decision == OpportunityDecision.WATCH]

        shortlist: list[OpportunityCandidate] = buys[:limit]
        if len(shortlist) < self.MIN_SHORTLIST and watches:
            remaining = max(0, self.MIN_SHORTLIST - len(shortlist))
            shortlist.extend(watches[:remaining])

        return shortlist[:limit]

    # one candidate -------------------------------------------------------
    def _score_one(self, feat: TickerFeatures) -> OpportunityCandidate:
        candidate = OpportunityCandidate(features=feat)

        # technical and risk are always on; the other four depend on toggles.
        candidate.technical = _score_technical(feat)
        candidate.risk = _score_risk(feat, self.weights)
        signals_used: list[str] = ["technical", "risk"]

        if self.use_prediction:
            candidate.prediction = _score_prediction(feat)
            signals_used.append("prediction")

        if self.use_sentiment:
            candidate.sentiment = _score_sentiment(feat)
            signals_used.append("sentiment")

        if self.use_fundamentals:
            candidate.fundamental = _score_fundamentals(feat)
            signals_used.append("fundamentals")

        if self.use_news:
            candidate.news = _score_news(feat)
            signals_used.append("news")

        candidate.signals_used = signals_used

        # freshness penalty
        if feat.freshness_days is not None and feat.freshness_days > self.weights.freshness_max_days:
            # small linear penalty per extra stale day, capped at 0.3 so
            # that a merely stale price cannot force an AVOID on its own.
            over = feat.freshness_days - self.weights.freshness_max_days
            candidate.freshness_penalty = min(0.3, 0.02 * over)

        # small profile-level nudges beyond the weighted sum.
        # conservative: extra boost when fundamentals and technicals agree;
        # aggressive: extra boost when momentum and prediction agree.
        candidate.profile_adjustment = _profile_adjustment(self.risk_profile, candidate)

        # weighted sum
        w = self.weights
        candidate.opportunity_score = (
            w.technical * candidate.technical
            + w.prediction * candidate.prediction
            + w.sentiment * candidate.sentiment
            + w.fundamental * candidate.fundamental
            + w.news * candidate.news
            + w.risk * candidate.risk
            + candidate.profile_adjustment
            - candidate.freshness_penalty
        )

        candidate.decision = _decide(candidate, feat, self.weights)
        candidate.confidence = _decision_confidence(
            candidate,
            feat,
            self.weights,
            use_prediction=self.use_prediction,
            use_sentiment=self.use_sentiment,
            use_fundamentals=self.use_fundamentals,
            use_news=self.use_news,
        )
        candidate.drivers, candidate.risks = _explain_drivers_and_risks(candidate, feat)

        return candidate


# ---------------------------------------------------------------------------
# individual component scorers
# ---------------------------------------------------------------------------


def _score_technical(feat: TickerFeatures) -> float:
    """momentum blend: weighted returns + rsi divergence + macd histogram.

    the weights below are internal to the technical component; they do
    not care about the user's risk profile. that nuance is applied when
    the overall opportunity_score is built.
    """
    parts: list[float] = []

    # weighted returns (20d gets the most weight)
    def _contrib(value: Optional[float], weight: float) -> None:
        if value is None:
            return
        # tanh keeps extreme values bounded; x4 scale means a 10% monthly
        # move maps to roughly 0.38, not 1.0 — we want room to go up.
        parts.append(math.tanh(value * 4.0) * weight)

    _contrib(feat.return_5d, 0.20)
    _contrib(feat.return_20d, 0.50)
    _contrib(feat.return_60d, 0.30)

    # rsi contribution: high rsi (70+) or low rsi (30-) are warnings, but
    # rsi between 50 and 65 is a mild bullish signal.
    if feat.rsi_14 is not None:
        rsi = feat.rsi_14
        if rsi >= 75:
            parts.append(-0.25)   # overbought
        elif rsi >= 50:
            parts.append(0.15)    # bullish zone
        elif rsi >= 35:
            parts.append(-0.05)   # neutral-bearish
        else:
            parts.append(-0.20)   # oversold, could be a value dip but risky

    # macd histogram: positive and expanding is bullish
    if feat.macd_histogram is not None:
        parts.append(max(-0.2, min(0.2, feat.macd_histogram / 2.0)))

    if not parts:
        return 0.0
    raw = sum(parts)
    return max(-1.0, min(1.0, raw))


def _score_prediction(feat: TickerFeatures) -> float:
    """5d forecast scaled by the model's own confidence.

    we multiply the raw return by 15 before tanh because a 5% move in 5
    days is already a strong signal for a single name; the mapping lands
    around 0.9 at that level instead of saturating to 1.0.
    """
    if feat.predicted_return_5d is None:
        return 0.0
    magnitude = math.tanh(feat.predicted_return_5d * 15.0)
    confidence = feat.prediction_confidence if feat.prediction_confidence is not None else 0.5
    return float(magnitude * confidence)


def _score_sentiment(feat: TickerFeatures) -> float:
    """use the FinBERT score directly, with a small dampening factor.

    sentiment is already in [-1, 1] when we receive it, so the work
    here is minimal: the 0.9 multiplier keeps a single loud headline
    from dominating the rest of the signals.
    """
    if feat.sentiment_score is None:
        return 0.0
    return float(max(-1.0, min(1.0, feat.sentiment_score * 0.9)))


def _score_fundamentals(feat: TickerFeatures) -> float:
    """value + profitability blend.

    we score each dimension independently and average the ones we have.
    missing fundamentals give 0 contribution rather than pretending the
    stock is average.
    """
    components: list[float] = []

    # pe ratio: 15 is roughly fair, sub-10 is cheap, above 40 is expensive
    if feat.pe_ratio is not None and feat.pe_ratio > 0:
        pe = feat.pe_ratio
        if pe < 10:
            components.append(0.6)
        elif pe < 20:
            components.append(0.3)
        elif pe < 35:
            components.append(-0.1)
        else:
            components.append(-0.4)

    # forward pe as a softer signal
    if feat.forward_pe is not None and feat.forward_pe > 0:
        fpe = feat.forward_pe
        if fpe < 15:
            components.append(0.3)
        elif fpe > 40:
            components.append(-0.2)

    # eps: positive is good, negative is a drag
    if feat.eps is not None:
        if feat.eps > 0:
            components.append(0.2)
        else:
            components.append(-0.3)

    # dividend yield acts as a small stability boost for yielders
    if feat.dividend_yield is not None and feat.dividend_yield > 2.0:
        components.append(0.15)

    if not components:
        return 0.0
    return float(max(-1.0, min(1.0, sum(components) / len(components))))


def _score_news(feat: TickerFeatures) -> float:
    """average headline sentiment, weighted by recency.

    we want very recent news to count more than a two-week-old story. we
    still cap the result in [-1, 1].
    """
    if not feat.headlines:
        return 0.0
    total_weight = 0.0
    weighted_sum = 0.0
    for idx, head in enumerate(feat.headlines):
        sentiment = float(head.get("sentiment_score") or 0.0)
        # newest headline weight 1.0, then 0.8, 0.6, 0.5, 0.4 ...
        weight = max(0.4, 1.0 - 0.15 * idx)
        weighted_sum += sentiment * weight
        total_weight += weight
    if total_weight == 0.0:
        return 0.0
    return float(max(-1.0, min(1.0, weighted_sum / total_weight)))


def _score_risk(feat: TickerFeatures, weights: ProfileWeights) -> float:
    """risk score: positive means low-risk, negative means high-risk.

    we punish drawdowns and high beta; we credit decent sharpe ratios.
    everything lives in [-1, 1].
    """
    parts: list[float] = []

    if feat.max_drawdown is not None:
        # max_drawdown is negative (-0.4 means -40%). the further below
        # the severe threshold it goes, the worse the score.
        drawdown = feat.max_drawdown
        if drawdown <= weights.max_drawdown_severe:
            parts.append(-0.8)
        elif drawdown <= -0.2:
            parts.append(-0.3)
        elif drawdown <= -0.1:
            parts.append(0.1)
        else:
            parts.append(0.3)

    if feat.volatility_annualized is not None:
        vol = feat.volatility_annualized
        if vol > 0.6:
            parts.append(-0.5)
        elif vol > 0.35:
            parts.append(-0.15)
        elif vol > 0.18:
            parts.append(0.1)
        else:
            parts.append(0.25)

    if feat.beta is not None:
        abs_beta = abs(feat.beta)
        if abs_beta > weights.beta_cap:
            parts.append(-0.4)
        elif abs_beta > 1.2:
            parts.append(-0.1)
        else:
            parts.append(0.1)

    if feat.sharpe_annualized is not None:
        sharpe = feat.sharpe_annualized
        if sharpe > 1.0:
            parts.append(0.3)
        elif sharpe > 0.3:
            parts.append(0.1)
        elif sharpe < -0.3:
            parts.append(-0.3)

    if not parts:
        return 0.0
    return float(max(-1.0, min(1.0, sum(parts) / len(parts))))


# ---------------------------------------------------------------------------
# decision confidence
# ---------------------------------------------------------------------------


def _decision_confidence(
    candidate: OpportunityCandidate,
    feat: TickerFeatures,
    weights: ProfileWeights,
    *,
    use_prediction: bool,
    use_sentiment: bool,
    use_fundamentals: bool,
    use_news: bool,
) -> float:
    """confidence we have in the final decision, not raw signal coverage.

    formula:
        0.35 * signal_agreement
      + 0.30 * score_margin
      + 0.20 * risk_quality
      + 0.15 * freshness_quality

    each term lives in [0, 1] and the output is clamped to [0, 1]. the llm
    status penalty is applied by the service layer, after the shortlist is
    reviewed — the scorer does not know whether openai answered.

    signal_agreement: share of ACTIVE signals pointing in the same
        direction as the final decision. we do not punish the user for
        muting signals on purpose.
    score_margin: how far the score stands above (or below) the band's
        threshold. a buy that scraped past the min is less confident than
        one with headroom.
    risk_quality: risk component remapped from [-1, 1] to [0, 1].
    freshness_quality: 1 if data is fresh enough for the profile, decays
        linearly after that.
    """
    active: list[float] = [candidate.technical, candidate.risk]
    if use_prediction:
        active.append(candidate.prediction)
    if use_sentiment:
        active.append(candidate.sentiment)
    if use_fundamentals:
        active.append(candidate.fundamental)
    if use_news:
        active.append(candidate.news)

    signal_agreement = _signal_agreement(candidate.decision, active)
    score_margin = _score_margin(candidate.opportunity_score, candidate.decision, weights)
    risk_quality = max(0.0, min(1.0, (candidate.risk + 1.0) / 2.0))
    freshness_quality = _freshness_quality(feat.freshness_days, weights.freshness_max_days)

    value = (
        0.35 * signal_agreement
        + 0.30 * score_margin
        + 0.20 * risk_quality
        + 0.15 * freshness_quality
    )
    # a thin price history is a real source of uncertainty; cap it here
    # instead of letting signal_agreement drag it down alone.
    if feat.degraded:
        value -= 0.10

    return round(max(0.0, min(1.0, value)), 3)


def _signal_agreement(
    decision: OpportunityDecision, components: list[float]
) -> float:
    """share of active components aligned with the decision sign."""
    nonzero = [c for c in components if abs(c) > 1e-6]
    if not nonzero:
        return 0.0

    if decision == OpportunityDecision.BUY_CANDIDATE:
        aligned = sum(1 for c in nonzero if c > 0)
    elif decision == OpportunityDecision.AVOID:
        aligned = sum(1 for c in nonzero if c < 0)
    else:
        # watch / insufficient: count components that are at least
        # meaningfully non-zero either way — we are not claiming direction.
        return min(1.0, len(nonzero) / max(1, len(components)))

    return aligned / len(nonzero)


def _score_margin(
    score: float,
    decision: OpportunityDecision,
    weights: ProfileWeights,
) -> float:
    """how far the score sits from the band threshold, in [0, 1].

    buy: (score - buy_min) / (1 - buy_min), clamped.
    watch: (score - watch_min) / (buy_min - watch_min), clamped.
    avoid: (-0.2 - score) / 0.8, clamped (the more negative, the larger).
    insufficient: 0 — by definition we have no margin to speak of.
    """
    if decision == OpportunityDecision.BUY_CANDIDATE:
        span = max(1e-6, 1.0 - weights.buy_score_min)
        return max(0.0, min(1.0, (score - weights.buy_score_min) / span))
    if decision == OpportunityDecision.WATCH:
        span = max(1e-6, weights.buy_score_min - weights.watch_score_min)
        return max(0.0, min(1.0, (score - weights.watch_score_min) / span))
    if decision == OpportunityDecision.AVOID:
        # AVOID is triggered at score <= -0.2 (or by hard vetos); use the
        # distance from -0.2 down to -1.0 as the margin.
        return max(0.0, min(1.0, (-0.2 - score) / 0.8))
    return 0.0


def _freshness_quality(
    freshness_days: int | None, max_days: int
) -> float:
    """1 when data is within the profile window, decays linearly after."""
    if freshness_days is None:
        return 0.0
    if freshness_days <= max_days:
        return 1.0
    # after max_days we lose 5pp per extra day, floor at 0.
    return max(0.0, 1.0 - 0.05 * (freshness_days - max_days))


# ---------------------------------------------------------------------------
# profile-level nudge and final decision
# ---------------------------------------------------------------------------


def _profile_adjustment(profile: RiskProfile, candidate: OpportunityCandidate) -> float:
    """small bonus/penalty applied after the weighted sum.

    this is where we bake in the "conservative wants convergence across
    signals" vs "aggressive rewards alignment between momentum and
    prediction" preferences described in the product spec.
    """
    if profile == RiskProfile.CONSERVATIVE:
        if candidate.fundamental > 0.3 and candidate.technical > 0.1 and candidate.risk > 0.0:
            return 0.05
        if candidate.risk < -0.3:
            return -0.08
        return 0.0

    if profile == RiskProfile.AGGRESSIVE:
        # momentum + positive prediction = bonus; otherwise slight penalty
        if candidate.technical > 0.2 and candidate.prediction > 0.15:
            return 0.06
        if candidate.technical < -0.2 and candidate.prediction < 0.0:
            return -0.05
        return 0.0

    # moderate: rewards broad agreement slightly
    positive = sum(
        1
        for v in (
            candidate.technical,
            candidate.prediction,
            candidate.sentiment,
            candidate.fundamental,
            candidate.news,
            candidate.risk,
        )
        if v > 0.1
    )
    if positive >= 4:
        return 0.03
    if positive <= 1:
        return -0.03
    return 0.0


def _decide(
    candidate: OpportunityCandidate,
    feat: TickerFeatures,
    weights: ProfileWeights,
) -> OpportunityDecision:
    """turn the final score and hard gates into an enum decision.

    policy:
        1. extreme risk (max drawdown far past the profile severe floor,
           huge beta, very negative score) -> AVOID regardless of score.
        2. otherwise, score picks a tentative band:
             score >= buy_score_min  -> BUY_CANDIDATE
             score >= watch_score_min -> WATCH
             else                     -> INSUFFICIENT_CONVICTION
        3. BUY_CANDIDATE is subject to directional guardrails; if any
           fire, we downgrade to WATCH. the model has to earn the buy
           label — we never let a high composite score alone override a
           clearly negative direction or a severe drawdown.
    """
    score = candidate.opportunity_score

    # --- 1) hard vetos to AVOID ---------------------------------------
    # drawdown 10pp past the severe threshold is an AVOID. e.g. on
    # conservative the severe level is -0.35, so -0.45 or worse = AVOID.
    if (
        feat.max_drawdown is not None
        and feat.max_drawdown <= weights.max_drawdown_severe - 0.10
    ):
        return OpportunityDecision.AVOID
    if feat.beta is not None and abs(feat.beta) > weights.beta_cap + 1.0:
        return OpportunityDecision.AVOID
    if score <= -0.2:
        return OpportunityDecision.AVOID

    # --- 2) tentative decision from the score -------------------------
    if score >= weights.buy_score_min:
        tentative = OpportunityDecision.BUY_CANDIDATE
    elif score >= weights.watch_score_min:
        tentative = OpportunityDecision.WATCH
    else:
        tentative = OpportunityDecision.INSUFFICIENT_CONVICTION

    # --- 3) guardrails: downgrade BUY_CANDIDATE to WATCH --------------
    # these checks only matter when the score wanted to call it a buy.
    # watch and insufficient already carry their own uncertainty.
    if tentative == OpportunityDecision.BUY_CANDIDATE:
        # a) explicit negative forecast: the model cannot say buy while
        #    its own prediction calls for a drop.
        if feat.predicted_return_5d is not None and feat.predicted_return_5d < 0:
            return OpportunityDecision.WATCH

        # b) overbought with non-positive forecast: classic exhaustion
        #    setup, hold off until momentum cools.
        if (
            feat.rsi_14 is not None
            and feat.rsi_14 >= weights.rsi_overbought
            and (
                feat.predicted_return_5d is None
                or feat.predicted_return_5d <= 0
            )
        ):
            return OpportunityDecision.WATCH

        # c) negative risk-adjusted return combined with a real drawdown.
        #    the -40% threshold is intentional and profile-agnostic: even
        #    aggressive should not label this a buy.
        if (
            feat.sharpe_annualized is not None
            and feat.sharpe_annualized < 0
            and feat.max_drawdown is not None
            and feat.max_drawdown < -0.40
        ):
            return OpportunityDecision.WATCH

        # d) drawdown at or past the per-profile severe floor but not
        #    extreme enough to AVOID: downgrade to watch.
        if (
            feat.max_drawdown is not None
            and feat.max_drawdown <= weights.max_drawdown_severe
        ):
            return OpportunityDecision.WATCH

        # e) thin history + barely-over-threshold score is not enough
        #    confidence to call it a buy; better land on watch.
        if feat.degraded and score < weights.buy_score_min + 0.10:
            return OpportunityDecision.WATCH

    return tentative


def _explain_drivers_and_risks(
    candidate: OpportunityCandidate,
    feat: TickerFeatures,
) -> tuple[list[str], list[str]]:
    """small deterministic descriptions the llm can later rewrite.

    when openai is down we still want the ui to show a couple of bullet
    points for each opportunity. these strings come from the numbers
    directly, so they never claim more than what we measured.
    """
    drivers: list[str] = []
    risks: list[str] = []

    if candidate.technical > 0.2:
        drivers.append("Positive momentum across 20d and 60d returns.")
    elif candidate.technical < -0.2:
        risks.append("Weak momentum across recent return windows.")

    if candidate.prediction > 0.2:
        drivers.append(
            f"5-day prediction forecasts {float(feat.predicted_return_5d or 0.0) * 100:.2f}% upside."
        )
    elif candidate.prediction < -0.1:
        risks.append(
            f"5-day prediction forecasts {float(feat.predicted_return_5d or 0.0) * 100:.2f}% downside."
        )

    if candidate.sentiment > 0.2:
        drivers.append(
            f"Recent sentiment reads {feat.sentiment_label or 'positive'} (score {feat.sentiment_score:.2f})."
        )
    elif candidate.sentiment < -0.2:
        risks.append(
            f"Recent sentiment reads {feat.sentiment_label or 'negative'} (score {feat.sentiment_score:.2f})."
        )

    if candidate.fundamental > 0.2:
        drivers.append(
            f"Fundamentals look attractive (PE {feat.pe_ratio}, EPS {feat.eps})."
        )
    elif candidate.fundamental < -0.2:
        risks.append(
            f"Fundamentals screen expensive or negative (PE {feat.pe_ratio}, EPS {feat.eps})."
        )

    if candidate.news > 0.2 and feat.news_count:
        drivers.append(f"{feat.news_count} recent headlines skew positive.")
    elif candidate.news < -0.2 and feat.news_count:
        risks.append(f"{feat.news_count} recent headlines skew negative.")

    if feat.max_drawdown is not None and feat.max_drawdown < -0.25:
        risks.append(
            f"Historical max drawdown {feat.max_drawdown * 100:.1f}% over the window."
        )
    if feat.volatility_annualized is not None and feat.volatility_annualized > 0.4:
        risks.append(
            f"Annualized volatility sits at {feat.volatility_annualized * 100:.1f}%."
        )
    if feat.degraded:
        risks.append("Limited price history available; treat with caution.")
    if feat.freshness_days is not None and feat.freshness_days > 3:
        risks.append(f"Last observation is {feat.freshness_days} day(s) old.")

    return drivers, risks
