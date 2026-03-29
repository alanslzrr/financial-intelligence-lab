"""we fetch historical data, run the ml model and return forecasts"""
from app.ml.price_predictor import PricePredictor
from app.schemas.prediction import PredictionRequest, PredictionResponse


class PredictionService:
    def __init__(self):
        self.predictor = PricePredictor()

    async def predict(self, request: PredictionRequest) -> PredictionResponse:
        """fetches price history and returns an n-day price forecast"""
        # TODO: fetch OHLCV data, run predictor, return response
        raise NotImplementedError("PredictionService not yet implemented")
