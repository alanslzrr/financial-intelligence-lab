from app.core.celery_app import celery_app


@celery_app.task(name="app.tasks.prediction.predict_prices", bind=True)
def predict_prices(self, asset_id: str, horizon_days: int = 5):
    """
    async task: predict prices with lstm/tft.
    we run this on the 'ml' queue.

    args:
        asset_id: uuid of the asset
        horizon_days: prediction horizon in days

    returns:
        dict with predictions
    """
    # TODO: implement when the prediction module is ready
    return {
        "asset_id": asset_id,
        "horizon_days": horizon_days,
        "status": "stub_completed",
    }
