from __future__ import annotations

import pandas as pd
from sklearn.linear_model import LinearRegression

from app.vision.scalogram import compute_parkinson_vol


class VolatilityForecaster:
    def __init__(self) -> None:
        self.lookback = 60
        self.horizon = 5

    def _prepare_ohlcv(self, ohlcv_df: pd.DataFrame) -> pd.DataFrame:
        frame = ohlcv_df.copy()
        frame.columns = [str(column).lower() for column in frame.columns]
        if "date" in frame.columns:
            frame["date"] = pd.to_datetime(frame["date"], utc=False)
            frame = frame.sort_values("date").set_index("date")
        else:
            frame.index = pd.to_datetime(frame.index, utc=False)
            frame = frame.sort_index()
        return frame

    def _base_har_features(self, ohlcv_df: pd.DataFrame) -> tuple[pd.DataFrame, pd.Series]:
        frame = self._prepare_ohlcv(ohlcv_df)
        vol = compute_parkinson_vol(frame["high"], frame["low"])
        vol_series = pd.Series(vol, index=frame.index, name="parkinson_vol")
        features = pd.DataFrame(index=frame.index)
        features["vol"] = vol_series
        features["har_1d"] = vol_series.shift(1)
        features["har_5d"] = vol_series.rolling(5).mean().shift(1)
        features["har_22d"] = vol_series.rolling(22).mean().shift(1)
        return features, vol_series

    def _build_training_frame(self, ohlcv_df: pd.DataFrame) -> pd.DataFrame:
        features, vol_series = self._base_har_features(ohlcv_df)
        future_target = pd.concat(
            [vol_series.shift(-offset) for offset in range(1, self.horizon + 1)],
            axis=1,
        ).mean(axis=1)
        features["target_5d"] = future_target
        return features.dropna().copy()

    def _build_inference_frame(self, ohlcv_df: pd.DataFrame) -> pd.DataFrame:
        features, _ = self._base_har_features(ohlcv_df)
        return features.dropna().copy()

    def _predict_har_rv(self, train_features: pd.DataFrame, test_row: pd.Series) -> float:
        if len(train_features) < 10:
            return float(test_row["vol"])

        model = LinearRegression()
        model.fit(
            train_features[["har_1d", "har_5d", "har_22d"]],
            train_features["target_5d"],
        )
        prediction = model.predict(test_row[["har_1d", "har_5d", "har_22d"]].to_frame().T)[0]
        return float(prediction)

    def predict(self, ticker: str, ohlcv_df: pd.DataFrame) -> dict:
        ticker = ticker.upper()
        train_features = self._build_training_frame(ohlcv_df)
        inference_features = self._build_inference_frame(ohlcv_df)
        if inference_features.empty:
            raise ValueError(f"insufficient volatility features for {ticker}")

        latest = inference_features.iloc[-1]
        har_prediction = self._predict_har_rv(train_features, latest)

        return {
            "ticker": ticker,
            "predicted_vol_5d": float(har_prediction),
            "model_used": "har_rv",
            "har_rv_prediction": float(har_prediction),
            "as_of_date": pd.Timestamp(latest.name).date(),
        }
