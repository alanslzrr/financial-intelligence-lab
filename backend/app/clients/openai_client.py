"""
client for the openai api.

we use this to generate market analysis with gpt-5 mini
through the openai responses api.
"""
import json
import logging
from typing import Optional, Dict, Any, List
from openai import OpenAI, OpenAIError
from app.core.config import settings

logger = logging.getLogger(__name__)


class OpenAIClient:
    """
    client to interact with the openai responses api.

    we use gpt-5 mini to generate financial analysis for assets and portfolios.
    this is a simple and robust implementation without retry logic.

    attributes:
        DEFAULT_MODEL: the model we use by default
        MAX_COMPLETION_TOKENS: token limit for the response
    """

    DEFAULT_MODEL = "gpt-5-mini"
    MAX_COMPLETION_TOKENS = 5000

    def __init__(self, api_key: Optional[str] = None):
        """
        sets up the openai client.

        args:
            api_key: optional api key, falls back to settings if not given
        """
        self.api_key = api_key or settings.openai_api_key

        if not self.api_key:
            logger.warning("OpenAI API Key no configurada.")
            self.client: Optional[OpenAI] = None
        else:
            self.client = OpenAI(api_key=self.api_key)

    def is_available(self) -> bool:
        """checks if the client is ready to use."""
        return self.client is not None

    def generate_analysis(
        self,
        prompt: str,
        model: Optional[str] = None,
        max_completion_tokens: Optional[int] = None,
        system_override: Optional[str] = None,
    ) -> Optional[str]:
        """
        generates analysis using the openai responses api.

        args:
            prompt: the prompt text for the analysis
            model: model to use, defaults to gpt-5-mini
            max_completion_tokens: max response tokens, defaults to 5000
            system_override: optional system prompt; defaults to the legacy
                Spanish financial-analyst persona used by asset/portfolio
                analysis callers

        returns:
            the generated analysis text or none if it fails
        """
        if not self.is_available():
            logger.error("Cliente OpenAI no disponible.")
            return None

        model = model or self.DEFAULT_MODEL
        max_tokens = max_completion_tokens or self.MAX_COMPLETION_TOKENS

        system_content = system_override or (
            "You are an expert financial analyst. Your analyses are objective, "
            "grounded in technical data, and always include appropriate "
            "disclaimers. You do not give direct investment advice."
        )

        try:
            logger.info(f"Solicitando analisis a {model}...")
            response = self.client.responses.create(
                model=model,
                input=[
                    {"role": "system", "content": system_content},
                    {"role": "user", "content": prompt},
                ],
                max_output_tokens=max_tokens,
            )

            return self._extract_text_from_response(response)

        except Exception as e:
            logger.error(
                "Error al generar analisis con OpenAI.",
                extra={
                    "exception": str(e),
                    "model": model,
                    "max_completion_tokens": max_tokens,
                    "prompt_preview": prompt[:300] if prompt else None,
                },
            )
            return None

    def generate_structured(
        self,
        system: str,
        user: str,
        model: Optional[str] = None,
        max_output_tokens: int = 2000,
        timeout_seconds: float = 20.0,) -> Optional[Dict[str, Any]]:
        """
        requests a JSON-mode response and parses it to a dict.

        uses the responses api json mode: text={"format": {"type": "json_object"}}.
        returns None on any failure (timeout, api error, empty output, invalid json).
        callers fall back to the deterministic branch when None is returned.
        """
        if not self.is_available():
            logger.warning("openai not available for structured call")
            return None

        model = model or self.DEFAULT_MODEL

        # max_retries=0: we have a deterministic fallback in every caller, so
        # retrying a 20s/60s timeout would multiply the /explain wall time
        # with no benefit. fail fast and let the caller degrade.
        try:
            client = self.client.with_options(
                timeout=timeout_seconds, max_retries=0
            )
            response = client.responses.create(
                model=model,
                input=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
                text={"format": {"type": "json_object"}},
                max_output_tokens=max_output_tokens,
            )
        except Exception as exc:
            logger.warning(
                "structured openai call failed",
                extra={"exception": str(exc), "model": model},
            )
            return None

        text = self._extract_message_text(response)
        if not text:
            logger.warning("structured openai call returned empty text")
            return None

        text = _strip_json_wrapper(text)

        # strict=False tolerates raw control characters (newlines, tabs) inside
        # json string values. the Responses API json_object mode is best-effort
        # and routinely emits unescaped \n in long prose fields — this is the
        # documented workaround.
        try:
            parsed = json.loads(text, strict=False)
        except json.JSONDecodeError:
            logger.warning("structured openai call returned invalid json")
            return None

        if not isinstance(parsed, dict):
            logger.warning("structured openai call returned non-object json")
            return None

        return parsed

    def _extract_text_from_response(self, response: Any) -> Optional[str]:
        """
        extracts the text from an openai responses api response.

        we try multiple strategies to get the content:
        1. direct output_text field
        2. reasoning.summary field for models with reasoning
        3. walk output[].summary for reasoning items
        4. walk output[].content[].text for message items

        args:
            response: the api response object

        returns:
            extracted text or none if no content is found
        """
        try:
            # strategy 1: direct output_text field
            output_text = getattr(response, "output_text", None)
            if output_text:
                text_str = str(output_text).strip()
                if text_str:
                    return text_str

            # strategy 2: reasoning.summary at response level
            reasoning = getattr(response, "reasoning", None)
            if reasoning:
                summary = None
                if isinstance(reasoning, dict):
                    summary = reasoning.get("summary")
                else:
                    summary = getattr(reasoning, "summary", None)

                if summary and isinstance(summary, str) and summary.strip():
                    return summary.strip()

            # strategies 3 and 4: walk output items
            parts: List[str] = []
            output_items = getattr(response, "output", None)

            if isinstance(output_items, dict):
                output_items = output_items.get("output")

            if not output_items:
                logger.error("Respuesta de OpenAI sin campo 'output'.")
                return None

            for item in output_items:
                item_type = self._get_item_type(item)

                # extract summary from reasoning items
                if item_type == "reasoning":
                    summary_text = self._extract_summary_from_item(item)
                    if summary_text:
                        parts.append(summary_text)
                    continue

                # extract content from message items
                content_text = self._extract_content_from_item(item)
                if content_text:
                    parts.append(content_text)

            analysis_text = "\n".join(parts).strip()
            if analysis_text:
                return analysis_text

            logger.error("Respuesta de OpenAI sin contenido de texto utilizable.")
            return None

        except Exception as parse_exc:
            logger.error(
                "Error al parsear la respuesta de OpenAI.",
                extra={"exception": str(parse_exc)},
            )
            return None

    def _extract_message_text(self, response: Any) -> Optional[str]:
        """
        extracts ONLY message content, ignoring reasoning summary items.

        used by the structured (json) path: reasoning summaries are prose
        and concatenating them in front of a json object breaks parsing.
        """
        try:
            output_text = getattr(response, "output_text", None)
            if output_text:
                text_str = str(output_text).strip()
                if text_str:
                    return text_str

            output_items = getattr(response, "output", None)
            if isinstance(output_items, dict):
                output_items = output_items.get("output")
            if not output_items:
                return None

            parts: List[str] = []
            for item in output_items:
                if self._get_item_type(item) == "reasoning":
                    continue
                content_text = self._extract_content_from_item(item)
                if content_text:
                    parts.append(content_text)

            return "\n".join(parts).strip() or None

        except Exception as parse_exc:
            logger.error(
                "Error extracting structured message text from OpenAI response.",
                extra={"exception": str(parse_exc)},
            )
            return None

    def _get_item_type(self, item: Any) -> Optional[str]:
        """gets the type of an output item."""
        if isinstance(item, dict):
            return item.get("type")
        return getattr(item, "type", None)

    def _extract_summary_from_item(self, item: Any) -> Optional[str]:
        """extracts the summary text from a reasoning item."""
        summary_list = None
        if isinstance(item, dict):
            summary_list = item.get("summary")
        else:
            summary_list = getattr(item, "summary", None)

        if not summary_list or not isinstance(summary_list, list):
            return None

        parts = []
        for summ in summary_list:
            if isinstance(summ, str):
                parts.append(summ)
            elif isinstance(summ, dict):
                text = summ.get("text") or summ.get("value")
                if text:
                    parts.append(str(text))
            else:
                text = getattr(summ, "text", None) or getattr(summ, "value", None)
                if text:
                    parts.append(str(text))

        return " ".join(parts) if parts else None

    def _extract_content_from_item(self, item: Any) -> Optional[str]:
        """extracts the text content from an item."""
        content_list = None
        if isinstance(item, dict):
            content_list = item.get("content")
        else:
            content_list = getattr(item, "content", None)

        if not content_list:
            return None

        parts = []
        for content in content_list:
            # grab the text field directly
            text_value = None
            if isinstance(content, dict):
                text_value = content.get("text")
            else:
                text_value = getattr(content, "text", None)

            if text_value:
                # the text can be a plain string or an object
                if isinstance(text_value, str):
                    parts.append(text_value)
                else:
                    extracted = self._extract_value(text_value)
                    if extracted:
                        parts.append(extracted)

        return "\n".join(parts) if parts else None

    def _extract_value(self, text_obj: Any) -> Optional[str]:
        """
        extracts the text value from a text object.

        handles different structures:
        - plain string
        - dict with a value key
        - dict with a segments key (recursive list)
        - object with a value attribute
        - list of fragments
        """
        if text_obj is None:
            return None

        if isinstance(text_obj, str):
            return text_obj

        if isinstance(text_obj, dict):
            if "value" in text_obj and text_obj["value"] is not None:
                return str(text_obj["value"])

            if "segments" in text_obj and isinstance(text_obj["segments"], list):
                seg_parts = []
                for seg in text_obj["segments"]:
                    v = self._extract_value(seg)
                    if v:
                        seg_parts.append(v)
                return " ".join(seg_parts) if seg_parts else None

        if isinstance(text_obj, list):
            sub_parts = []
            for frag in text_obj:
                v = self._extract_value(frag)
                if v:
                    sub_parts.append(v)
            return " ".join(sub_parts) if sub_parts else None

        value = getattr(text_obj, "value", None)
        if value is not None:
            return str(value)

        return str(text_obj)

    def generate_asset_analysis(
        self,
        symbol: str,
        indicators: Dict[str, Any],
        price_history: List[Dict[str, float]],
    ) -> Optional[str]:
        """
        generates a technical analysis for a specific asset.

        args:
            symbol: asset ticker
            indicators: dict with calculated technical indicators
            price_history: price history for the asset

        returns:
            analysis text or none if it fails
        """
        if not self.is_available():
            return None

        prompt = self._build_asset_prompt(symbol, indicators, price_history)
        return self.generate_analysis(prompt)

    def generate_portfolio_analysis(
        self,
        portfolio_data: Dict[str, Any],
        positions: List[Dict[str, Any]],
    ) -> Optional[str]:
        """
        generates an analysis for a whole portfolio.

        args:
            portfolio_data: general portfolio data
            positions: list of positions in the portfolio

        returns:
            analysis text or none if it fails
        """
        if not self.is_available():
            return None

        prompt = self._build_portfolio_prompt(portfolio_data, positions)
        return self.generate_analysis(prompt)

    def _build_asset_prompt(
        self,
        symbol: str,
        indicators: Dict[str, Any],
        price_history: List[Dict[str, float]],
    ) -> str:
        """
        builds the prompt for an individual asset analysis.

        args:
            symbol: asset ticker
            indicators: calculated technical indicators
            price_history: price history

        returns:
            formatted prompt for the model
        """
        if len(price_history) >= 2:
            latest_price = price_history[0]["close"]
            week_ago_price = price_history[min(5, len(price_history) - 1)]["close"]
            price_change = (
                (latest_price - week_ago_price) / week_ago_price
            ) * 100
        else:
            latest_price = indicators.get("current_price", 0)
            price_change = 0

        prompt = f"""TECHNICAL ANALYSIS: {symbol}

MARKET DATA:
- Current price: ${latest_price:.2f}
- Weekly change: {price_change:+.2f}%

TECHNICAL INDICATORS:"""

        if indicators.get("rsi"):
            prompt += f"\n- RSI(14): {indicators['rsi']:.2f}"

        if indicators.get("macd"):
            macd = indicators["macd"]
            prompt += (
                f"\n- MACD: {macd['macd']:.2f} | Signal: {macd['signal']:.2f} | "
                f"Histogram: {macd['macd'] - macd['signal']:.2f}"
            )

        if indicators.get("trend"):
            prompt += f"\n- Identified trend: {indicators['trend']}"

        prompt += """

ANALYSIS REQUIREMENTS (200 words):

1. MOMENTUM AND DIRECTION
   - Evaluate directional strength from RSI and recent price change
   - Assess whether momentum is sustainable or shows signs of exhaustion

2. TECHNICAL STRUCTURE
   - Interpret the MACD/Signal relationship and their divergence
   - Check for coherence across indicators (convergence vs divergence)

3. CRITICAL LEVELS
   - Identify implied support and resistance zones
   - Indicate the expected volatility range

4. RISK CONTEXT
   - Assess overbought / oversold conditions
   - Describe the current risk/return profile of the asset

Use professional technical terminology: momentum, implied volatility, technical levels,
buying/selling pressure, consolidation, potential breakout, trading range."""
        return prompt

    def _build_portfolio_prompt(
        self,
        portfolio_data: Dict[str, Any],
        positions: List[Dict[str, Any]],
    ) -> str:
        """
        builds the prompt for a portfolio analysis.

        args:
            portfolio_data: general portfolio metrics
            positions: list of active positions

        returns:
            formatted prompt for the model
        """
        total_value = portfolio_data.get("total_value", 0)
        gain_loss_percent = portfolio_data.get("gain_loss_percent", 0)

        prompt = f"""PORTFOLIO ANALYSIS

GENERAL METRICS:
- Total value under management: ${total_value:,.2f}
- Cumulative performance: {gain_loss_percent:+.2f}%

TOP 10 POSITIONS COMPOSITION:"""

        for pos in positions[:10]:
            symbol = pos.get("symbol", "?")
            value = pos.get("value", 0)
            weight = (value / total_value * 100) if total_value > 0 else 0
            prompt += (
                f"\n- {symbol}: ${value:,.2f} ({weight:.1f}% of total)"
            )

        prompt += """

ANALYSIS REQUIREMENTS (250 words):

1. CONCENTRATION ASSESSMENT
   - Analyze capital distribution and concentration in top holdings
   - Identify sector or asset-class concentration where evident
   - Evaluate the impact of core positions on aggregate risk

2. STRUCTURAL RISK PROFILE
   - Describe the balance between large-cap and small-cap positions
   - Identify implicit exposure to risk factors (growth/value, sector)
   - Assess expected correlation across core holdings

3. DIVERSIFICATION EFFICIENCY
   - Evaluate whether the number and weighting of positions optimizes diversification
   - Identify possible redundancies or sector coverage gaps
   - Weigh idiosyncratic risk against systematic risk

4. PERFORMANCE INTERPRETATION
   - Contextualize cumulative return against expected volatility
   - Identify main return drivers (concentration in winners/losers)
   - Describe performance consistency and possible sources of alpha/beta

Use institutional terminology: diversification, risk concentration, implied beta,
asset correlation, tracking error, drawdown potential, factor exposure, capital allocation efficiency."""
        return prompt


def _strip_json_wrapper(text: str) -> str:
    """
    strips markdown code fences and leading/trailing prose around a json object.

    some models return ```json ... ``` or add a one-line preamble even under
    json mode. we cut to the first '{' and the last '}' to be lenient.
    """
    stripped = text.strip()
    if stripped.startswith("```"):
        # remove opening fence (optionally with language tag)
        first_nl = stripped.find("\n")
        if first_nl != -1:
            stripped = stripped[first_nl + 1 :]
        if stripped.endswith("```"):
            stripped = stripped[:-3]
        stripped = stripped.strip()

    start = stripped.find("{")
    end = stripped.rfind("}")
    if start > 0 and end > start:
        return stripped[start : end + 1]
    return stripped
