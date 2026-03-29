"""
structured data extractor - gap 4 (computer vision).

we parse raw ocr text into structured financial operations (date, description, amount, type).
"""
import re
from datetime import date


class Extractor:
    """
    parses raw ocr text from financial documents into structured data.

    we use regex patterns to identify:
    - dates (various formats: DD/MM/YYYY, YYYY-MM-DD, etc)
    - monetary amounts (1.234,56 or 1,234.56 formats)
    - operation types (compra, venta, dividendo, comision, etc)
    """

    DATE_PATTERNS = [
        r"\b(\d{2}/\d{2}/\d{4})\b",
        r"\b(\d{4}-\d{2}-\d{2})\b",
        r"\b(\d{2}-\d{2}-\d{4})\b",
    ]

    AMOUNT_PATTERN = r"[-+]?\d{1,3}(?:[.,]\d{3})*(?:[.,]\d{2})"

    OPERATION_KEYWORDS = {
        "buy": ["compra", "buy", "adquisición", "suscripción"],
        "sell": ["venta", "sell", "reembolso"],
        "dividend": ["dividendo", "dividend", "distribución"],
        "fee": ["comisión", "fee", "gasto", "cargo"],
    }

    def extract(self, raw_text: str) -> list[dict]:
        """
        parses raw ocr text and returns a list of extracted operations.

        returns:
            list of dicts with keys: date, description, amount, currency,
            operation_type, raw_text (line)
        """
        # TODO: implement line-by-line parsing logic
        raise NotImplementedError("Extractor not yet implemented")

    def _detect_operation_type(self, line: str) -> str:
        line_lower = line.lower()
        for op_type, keywords in self.OPERATION_KEYWORDS.items():
            if any(kw in line_lower for kw in keywords):
                return op_type
        return "unknown"

    def _parse_amount(self, text: str) -> float | None:
        matches = re.findall(self.AMOUNT_PATTERN, text)
        if not matches:
            return None
        # normalize: remove thousand separators, normalize decimal point
        raw = matches[0].replace(".", "").replace(",", ".")
        try:
            return float(raw)
        except ValueError:
            return None
