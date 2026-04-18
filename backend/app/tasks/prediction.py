from app.core.celery_app import celery_app
from app.schemas.prediction import PredictionRequest
from app.services.prediction_service import PredictionService
from app.tasks.utils import complete_tracked_session, fail_tracked_session, open_tracked_session


@celery_app.task(name="app.tasks.prediction.predict_prices", bind=True)
def predict_prices(self, symbol: str, horizon_days: int = 5, user_id: str | None = None):
    """
    async task: predict prices with lstm/tft.
    we run this on the 'ml' queue.

    args:
        symbol: traded symbol
        horizon_days: prediction horizon in days

    returns:
        dict with predictions
    """
    db, tracker = open_tracked_session(
        task_id=self.request.id,
        task_type="prediction",
        input_params={"symbol": symbol, "horizon_days": horizon_days},
        user_id=user_id,
    )
    try:
        service = PredictionService(db)
        response = service.predict_symbol(
            symbol=symbol,
            request=PredictionRequest(horizon_days=horizon_days),
        )
        payload = response.model_dump(mode="json")
        complete_tracked_session(db, tracker, payload)
        return payload
    except Exception as exc:
        fail_tracked_session(db, tracker, exc)
        raise
