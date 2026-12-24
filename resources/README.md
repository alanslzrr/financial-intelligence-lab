# Resources

Datasets, results and figures written by the notebooks, with the sources they come from. The backend reads part of these files at run time.

## Stored files

| Folder in `datasets/` | Content | Written by |
|---|---|---|
| `prices/` | Daily OHLCV files for 63 stocks, January 2020 to March 2025. The experiments use the 52 stocks listed in `metadata/` | Notebook 00 |
| `macro/` | Eight FRED series: policy rate, Treasury yields and spread, VIX, dollar index, CPI, unemployment | Notebook 00 |
| `fundamentals/` | One snapshot of sector, valuation ratios, beta and volume per stock | Notebook 00 |
| `metadata/` | Universe, sectors, experiment dates and news coverage per ticker | Notebook 00 |
| `sentiment/` | FinBERT score of each headline, daily scores and validation metrics | Notebook 01 |
| `predictions/` | Out-of-sample forecasts of five models and validation metrics | Notebook 02 |
| `optimization/` | Portfolio returns, weight search, rebalancing log and solver validation | Notebook 03 |
| `vision/` | Volatility and regime forecasts with their metrics; see its [README](datasets/vision/README.md) | Notebooks 04 and 06 |
| `ablation/` | Bootstrap results, comparison table and figures | Notebook 05 |

The LSTM weights are in [`ml_models/lstm/`](../ml_models/lstm/), one folder per stock.

Not included in Git: the FNSPID articles (`datasets/news/*.json`) and the ViT embeddings (`datasets/vision/embeddings_*`). Notebooks 00 and 04 create them.

## Data sources

| Source | Use | Licence or terms |
|---|---|---|
| [FNSPID](https://huggingface.co/datasets/Zihan1004/FNSPID) (Dong, Fan and Peng, KDD 2024) | News from 2020 to 2023. The stored headline scores include its headlines | CC BY-NC 4.0, as recorded in notebook 00 |
| [Yahoo Finance](https://finance.yahoo.com) through `yfinance` | Prices and fundamentals | Terms of Yahoo |
| [FRED](https://fred.stlouisfed.org) | Macroeconomic series | Terms of FRED and of each series |
| [Financial PhraseBank](https://huggingface.co/datasets/takala/financial_phrasebank) | Validation of FinBERT; not stored | CC BY-NC-SA 3.0 |
| [FiQA-2018](https://huggingface.co/datasets/pauri32/fiqa-2018) | Validation of FinBERT; not stored | Not stated in the dataset card |

## Pre-trained models

The weights are downloaded on first use and are not stored in Git.

| Model | Use | Licence |
|---|---|---|
| [ProsusAI/finbert](https://huggingface.co/ProsusAI/finbert) | Sentiment of headlines, in notebook 01 and in the backend (`app/ml/finbert_scorer.py`) | CC BY-NC-SA 4.0 |
| [google/timesfm-2.5-200m-pytorch](https://huggingface.co/google/timesfm-2.5-200m-pytorch) | Zero-shot return forecast, notebook 02 | Apache 2.0 |
| ViT-B/16 from [torchvision](https://docs.pytorch.org/vision/stable/models/vision_transformer.html), default ImageNet weights | Scalogram embeddings, notebook 04 | See torchvision |

## External services

| Service | Endpoints used by the backend | Variable |
|---|---|---|
| [Alpha Vantage](https://www.alphavantage.co/documentation/) | `GLOBAL_QUOTE`, `TIME_SERIES_DAILY`, `SYMBOL_SEARCH`, `NEWS_SENTIMENT` | `ALPHA_VANTAGE_API_KEY` |
| [Twelve Data](https://twelvedata.com/docs) | `quote`, `time_series` and `symbol_search`, when Alpha Vantage is not available | `TWELVE_DATA_API_KEY` |
| [Finnhub](https://finnhub.io/docs/api) | `company-news` | `FINNHUB_API_KEY` |
| [OpenAI](https://platform.openai.com/docs/api-reference/responses) | Responses API, for written explanations | `OPENAI_API_KEY` |

The steps to obtain each key are in [config/README.md](../config/README.md).
