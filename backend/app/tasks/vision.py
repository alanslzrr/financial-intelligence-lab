from app.core.celery_app import celery_app
from app.models.asset import AssetType
from app.models.prediction import Prediction
from app.repositories.asset import AssetRepository
from app.services.data_loader import load_ohlcv_frame
from app.services.market_service import MarketDataService
from app.tasks.utils import complete_tracked_session, fail_tracked_session, open_tracked_session
from app.vision.volatility_forecaster import VolatilityForecaster


@celery_app.task(name="app.tasks.vision.predict_volatility", bind=True)
def predict_volatility(self, asset_symbol: str, user_id: str | None = None):
    db, tracker = open_tracked_session(
        task_id=self.request.id,
        task_type="vision",
        input_params={"asset_symbol": asset_symbol},
        user_id=user_id,
    )
    try:
        market_service = MarketDataService(db)
        forecaster = VolatilityForecaster()
        frame = load_ohlcv_frame(asset_symbol, market_service=market_service, days=180)
        result = forecaster.predict(asset_symbol, frame)

        asset_repo = AssetRepository(db)
        asset = asset_repo.get_by_symbol(asset_symbol.upper())
        if asset is None:
            asset = asset_repo.get_or_create(
                symbol=asset_symbol.upper(),
                name=asset_symbol.upper(),
                asset_type=AssetType.STOCK,
                currency="USD",
            )

        record = Prediction(
            asset_id=asset.id,
            model_name=f"{result['model_used']}_volatility",
            horizon_days=5,
            predicted_price=result["predicted_vol_5d"],
            predicted_direction="UP",
            confidence=None,
            features_used={"har_rv_prediction": result["har_rv_prediction"]},
        )
        db.add(record)
        db.commit()

        complete_tracked_session(db, tracker, result)
        return result
    except Exception as exc:
        fail_tracked_session(db, tracker, exc)
        raise
