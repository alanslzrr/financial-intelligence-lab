"""shared FinBERT scorer used by sentiment service and portfolio news radar.

extracted from sentiment_service.py to avoid duplicating model loads when
multiple services need to score financial text. the module-level instance
keeps a single tokenizer/model alive for the process lifetime.
"""
from __future__ import annotations

from threading import Lock


_LABEL_MAP = {0: "positive", 1: "negative", 2: "neutral"}


class FinBERTScorer:
    """lazy-loaded FinBERT scorer with single-text and batch APIs."""

    def __init__(self) -> None:
        self._tokenizer = None
        self._model = None
        self._lock = Lock()

    def _load(self) -> None:
        if self._model is not None:
            return
        with self._lock:
            if self._model is not None:
                return
            from transformers import BertForSequenceClassification, BertTokenizer

            self._tokenizer = BertTokenizer.from_pretrained("ProsusAI/finbert")
            self._model = BertForSequenceClassification.from_pretrained("ProsusAI/finbert")
            self._model.eval()

    def score(self, text: str) -> tuple[float, str, float]:
        """returns (score, label, confidence) for a single text.

        score is positive_prob - negative_prob in [-1, 1]; label is the argmax
        class; confidence is the probability of the chosen class.
        """
        import torch

        self._load()
        inputs = self._tokenizer(text, return_tensors="pt", truncation=True, max_length=512)
        with torch.no_grad():
            logits = self._model(**inputs).logits
        probs = torch.softmax(logits, dim=-1).squeeze()
        label_idx = int(probs.argmax().item())
        score = float((probs[0] - probs[1]).item())
        confidence = float(probs[label_idx].item())
        return round(score, 4), _LABEL_MAP[label_idx], round(confidence, 4)

    def score_batch(self, texts: list[str]) -> list[tuple[float, str, float]]:
        """scores a list of texts in a single forward pass.

        much faster than calling score() in a loop when puntuating tens of
        headlines for the news radar (one tokenization + one inference).
        """
        if not texts:
            return []

        import torch

        self._load()
        inputs = self._tokenizer(
            texts,
            return_tensors="pt",
            truncation=True,
            max_length=512,
            padding=True,
        )
        with torch.no_grad():
            logits = self._model(**inputs).logits
        probs = torch.softmax(logits, dim=-1)

        results: list[tuple[float, str, float]] = []
        for row in probs:
            label_idx = int(row.argmax().item())
            score = float((row[0] - row[1]).item())
            confidence = float(row[label_idx].item())
            results.append((round(score, 4), _LABEL_MAP[label_idx], round(confidence, 4)))
        return results


# module-level singleton: every consumer imports this same instance so the
# transformer weights are loaded at most once per process.
finbert_scorer = FinBERTScorer()
