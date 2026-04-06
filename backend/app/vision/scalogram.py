from __future__ import annotations

import numpy as np
import pywt
from PIL import Image


def compute_parkinson_vol(high, low) -> np.ndarray:
    high_arr = np.asarray(high, dtype=float)
    low_arr = np.asarray(low, dtype=float)
    ratio = np.maximum(high_arr / np.maximum(low_arr, 1e-12), 1e-12)
    return np.log(ratio) / (2.0 * np.sqrt(np.log(2.0)))


def _jet_colormap(values: np.ndarray) -> np.ndarray:
    x = np.clip(values, 0.0, 1.0)
    red = np.clip(1.5 - np.abs(4.0 * x - 3.0), 0.0, 1.0)
    green = np.clip(1.5 - np.abs(4.0 * x - 2.0), 0.0, 1.0)
    blue = np.clip(1.5 - np.abs(4.0 * x - 1.0), 0.0, 1.0)
    rgb = np.stack([red, green, blue], axis=-1)
    return (rgb * 255).astype(np.uint8)


def vol_to_scalogram(
    vol_series,
    wavelet: str = "cmor1.5-1.0",
    scales: np.ndarray | None = None,
    img_size: int = 224,
) -> np.ndarray:
    series = np.asarray(vol_series, dtype=float)
    if series.ndim != 1:
        raise ValueError("vol_series must be one-dimensional")

    if len(series) == 0:
        raise ValueError("vol_series cannot be empty")

    centered = series - np.nanmean(series)
    std = float(np.nanstd(centered))
    normalized = centered / std if std > 1e-12 else centered

    if scales is None:
        scales = np.arange(1, min(64, len(series)) + 1)

    coeffs, _ = pywt.cwt(normalized, scales=scales, wavelet=wavelet)
    power = np.abs(coeffs)
    power -= power.min()
    denominator = float(power.max())
    if denominator > 1e-12:
        power /= denominator

    colored = _jet_colormap(power)
    image = Image.fromarray(colored).resize((img_size, img_size), Image.Resampling.BILINEAR)
    return np.asarray(image, dtype=np.uint8)
