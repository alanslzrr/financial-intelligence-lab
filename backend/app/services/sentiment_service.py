"""we fetch news, run nlp and return sentiment scores"""
from app.clients.news_client import NewsClient
from app.schemas.sentiment import SentimentResponse, NewsItem


class SentimentService:
    def __init__(self):
        self.news_client = NewsClient()
        # we load the model lazily on first use to avoid slow startup
        self._tokenizer = None
        self._model = None

    def _load_model(self):
        """loads the finbert model on first call"""
        if self._model is None:
            from transformers import BertTokenizer, BertForSequenceClassification
            import torch
            self._tokenizer = BertTokenizer.from_pretrained("ProsusAI/finbert")
            self._model = BertForSequenceClassification.from_pretrained("ProsusAI/finbert")
            self._model.eval()

    def _score_text(self, text: str) -> tuple[float, str]:
        """runs finbert on a single text and returns (score, label)"""
        import torch
        self._load_model()
        inputs = self._tokenizer(text, return_tensors="pt", truncation=True, max_length=512)
        with torch.no_grad():
            logits = self._model(**inputs).logits
        probs = torch.softmax(logits, dim=-1).squeeze()
        # finbert labels: 0=positive, 1=negative, 2=neutral
        label_map = {0: "positive", 1: "negative", 2: "neutral"}
        label_idx = probs.argmax().item()
        # score: positive prob minus negative prob (-1 to 1)
        score = (probs[0] - probs[1]).item()
        return round(score, 4), label_map[label_idx]

    async def get_symbol_sentiment(self, symbol: str, limit: int = 10) -> SentimentResponse:
        """fetches news, scores each item and returns the aggregated result"""
        # TODO: implement full pipeline
        raise NotImplementedError("SentimentService not yet implemented")

    async def get_portfolio_sentiment(self, portfolio_id: int) -> dict:
        """aggregates sentiment across all assets in a portfolio"""
        raise NotImplementedError("Portfolio sentiment not yet implemented")
