from app.core.celery_app import celery_app


@celery_app.task(name="app.tasks.sentiment.analyze_news", bind=True)
def analyze_news(self, asset_id: str, news_items: list[dict]):
    """
    async task: analyze news sentiment with finbert.
    we run this on the 'ml' queue.

    args:
        asset_id: uuid of the asset
        news_items: list of {"headline": str, "source": str, "datetime": str}

    returns:
        dict with analysis results
    """
    # TODO: implement when the nlp module is ready
    return {
        "asset_id": asset_id,
        "scores_count": len(news_items),
        "status": "stub_completed",
    }
