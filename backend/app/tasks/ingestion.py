from app.core.celery_app import celery_app


@celery_app.task(name="app.tasks.ingestion.ingest_prices", bind=True)
def ingest_prices(self, tickers: list[str] | None = None):
    """
    async task: download historical prices.
    we run this on the 'ingestion' queue.

    args:
        tickers: list of symbols. if none we use all active assets.

    returns:
        dict with ingestion summary
    """
    # TODO: implement when the ingestion module is ready
    return {
        "tickers": tickers or [],
        "status": "stub_completed",
    }


@celery_app.task(name="app.tasks.ingestion.ingest_news", bind=True)
def ingest_news(self, tickers: list[str] | None = None):
    """
    async task: download recent news.
    we run this on the 'ingestion' queue.

    args:
        tickers: list of symbols.

    returns:
        dict with ingestion summary
    """
    # TODO: implement when the ingestion module is ready
    return {
        "tickers": tickers or [],
        "status": "stub_completed",
    }
