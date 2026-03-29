"""
price predictor - gap 3 (advanced ml).

we support lstm and transformer architectures for financial time-series forecasting.
"""
import os


class PricePredictor:
    """
    wraps an lstm or transformer model for n-day price forecasting.

    training flow (notebook 03_price_prediction.ipynb):
    1. fetch ohlcv data via yfinance
    2. normalize + create sliding-window sequences
    3. train model
    4. evaluate mae / rmse on test split
    5. save weights to HUGGINGFACE_CACHE_DIR or local path

    inference flow (this class):
    1. load saved weights
    2. fetch recent ohlcv window
    3. normalize with the same scaler
    4. forward pass then denormalize and return forecasts
    """

    def __init__(self):
        self.model_type = os.getenv("PREDICTION_MODEL_TYPE", "lstm")
        self.horizon = int(os.getenv("PREDICTION_HORIZON_DAYS", "5"))
        self._model = None

    def _load_model(self):
        """loads saved model weights on first use."""
        # TODO: implement model loading
        raise NotImplementedError("Model loading not yet implemented")

    def predict(self, symbol: str, ohlcv_data) -> list[dict]:
        """
        runs inference on recent ohlcv data.

        returns a list of {date, predicted_price, confidence_lower, confidence_upper}.
        """
        raise NotImplementedError("PricePredictor.predict not yet implemented")
