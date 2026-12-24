# Volatility and regime outputs

Files written by [notebook 04](../../../notebooks/04_volatility_prediction.ipynb) (volatility forecasts) and [notebook 06](../../../notebooks/06_visual_regime_module.ipynb) (regime detection).

| File | Content |
|---|---|
| `parkinson_volatility.parquet` | Daily Parkinson volatility of the 52 stocks, 68,195 rows |
| `vol_predictions_<RUN_TAG>.parquet` | Walk-forward forecasts of four models: trailing mean, HAR-RV, LSTM and LSTM with scalogram embeddings, 5,251 rows |
| `vol_metrics.json` | MSE, RMSE, MAE and R² per model |
| `signal_value.json` | MAE of HAR-RV and of the model with embeddings against the trailing 5-day mean |
| `example_scalogram.png` | Sample wavelet scalogram |
| `regime_module/test_metrics.json` | Regime detection: metrics per quarter and pooled, for the CNN and the logistic regression |
| `regime_module/test_predictions.parquet` | Probabilities and targets of the 5,200 test samples |
| `embeddings_<RUN_TAG>/` | ViT-B/16 embeddings, one file per sample. Not included in Git |

`RUN_TAG` encodes the parameters of the run, so that files from different settings are not mixed: `lb60_h5_img224_cmor1.5-1.0` stands for a window of 60 days, a horizon of 5 days, images of 224 pixels and the complex Morlet wavelet.

To rebuild the files, run notebook 04 and then notebook 06. In notebook 04, `FORCE_RECOMPUTE = True` repeats the extraction of embeddings and the training.
