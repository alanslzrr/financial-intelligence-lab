import asyncio

from app.core.celery_app import celery_app
from app.services.sentiment_service import SentimentService
from app.tasks.utils import complete_tracked_session, fail_tracked_session, open_tracked_session


@celery_app.task(name="app.tasks.sentiment.analyze_news", bind=True)
def analyze_news(self, symbol: str, news_items: list[dict] | None = None, user_id: str | None = None):
    """
    async task: analyze news sentiment with finbert.
    we run this on the 'ml' queue.

    args:
        symbol: traded symbol
        news_items: optional raw news payload

    returns:
        dict with analysis results
    """
    db, tracker = open_tracked_session(
        task_id=self.request.id,
        task_type="sentiment",
        input_params={"symbol": symbol, "news_items": news_items or []},
        user_id=user_id,
    )
    try:
        service = SentimentService(db)
        response = asyncio.run(service.get_symbol_sentiment(symbol, limit=10))
        service.save_symbol_sentiment(symbol, response)
        payload = response.model_dump(mode="json")
        complete_tracked_session(db, tracker, payload)
        return payload
    except Exception as exc:
        fail_tracked_session(db, tracker, exc)
        raise
