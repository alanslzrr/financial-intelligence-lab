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

    def _build_volatility_frame(self, ohlcv_df: pd.DataFrame) -> pd.DataFrame:
        frame = self._prepare_ohlcv(ohlcv_df)
        vol = compute_parkinson_vol(frame["high"], frame["low"])
        vol_series = pd.Series(vol, index=frame.index, name="parkinson_vol")
        future_target = pd.concat(
            [vol_series.shift(-offset) for offset in range(1, self.horizon + 1)],
            axis=1,
        ).mean(axis=1)
        features = pd.DataFrame(index=frame.index)
        features["vol"] = vol_series
        features["har_1d"] = vol_series.shift(1)
        features["har_5d"] = vol_series.rolling(5).mean().shift(1)
        features["har_22d"] = vol_series.rolling(22).mean().shift(1)
        features["target_5d"] = future_target
        return features.dropna().copy()

    def _predict_har_rv(self, features: pd.DataFrame) -> float:
        if len(features) < 10:
            return float(features["vol"].iloc[-1])

        train = features.iloc[:-1]
        test = features.iloc[-1]
        model = LinearRegression()
        model.fit(train[["har_1d", "har_5d", "har_22d"]], train["target_5d"])
        prediction = model.predict(test[["har_1d", "har_5d", "har_22d"]].to_frame().T)[0]
        return float(prediction)

    def predict(self, ticker: str, ohlcv_df: pd.DataFrame) -> dict:
        ticker = ticker.upper()
        features = self._build_volatility_frame(ohlcv_df)
        har_prediction = self._predict_har_rv(features)

        return {
            "ticker": ticker,
            "predicted_vol_5d": float(har_prediction),
            "model_used": "har_rv",
            "har_rv_prediction": float(har_prediction),
        }
