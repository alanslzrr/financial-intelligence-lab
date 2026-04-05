# vision

Outputs from notebook 04 (volatility prediction with CWT scalograms).

## files

| file | format | description |
|---|---|---|
| `parkinson_volatility.parquet` | parquet | daily Parkinson volatility for all 52 tickers (68,195 rows) |
| `vol_predictions_<RUN_TAG>.parquet` | parquet | walk-forward predictions from 4 models: naive, HAR-RV, LSTM-only, dual-path (5,251 rows) |
| `vol_metrics.json` | json | aggregate MSE, RMSE, MAE, R² per model |
| `signal_value.json` | json | MAE comparison of HAR-RV and dual-path vs trailing 5-day average |
| `example_scalogram.png` | png | one sample CWT scalogram for visual reference |
| `embeddings_<RUN_TAG>/` | .npy | cached ViT-B/16 embeddings, one per sample (13,004 files, ~40 MB). **git-ignored** |

## RUN_TAG

Cache files are tagged with experiment parameters to avoid stale reuse:

```
RUN_TAG = f"lb{LOOKBACK}_h{HORIZON}_img{IMG_SIZE}_{WAVELET}"
```

Current tag is `lb60_h5_img224_cmor1.5-1.0`

## how to regenerate

If we need to regenerate, we need to run notebook `04_volatility_prediction.ipynb`. Set `FORCE_RECOMPUTE = True` in the setup cell to force re-extraction of embeddings and retraining.
