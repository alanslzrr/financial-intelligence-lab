from app.core.celery_app import celery_app


@celery_app.task(name="app.tasks.rebalancing.generate_recommendation", bind=True)
def generate_recommendation(self, portfolio_id: str, signals: dict | None = None):
    """
    async task: generate a rebalancing recommendation.
    we run this on the 'default' queue.

    args:
        portfolio_id: uuid of the portfolio
        signals: input signals (sentiment, predictions, etc)

    returns:
        dict with the rebalancing recommendation
    """
    # TODO: implement when the optimization module is ready
    return {
        "portfolio_id": portfolio_id,
        "status": "stub_completed",
    }
