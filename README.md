# Financial Intelligence Lab

[![CI](https://github.com/alanslzrr/financial-intelligence-lab/actions/workflows/ci.yml/badge.svg)](https://github.com/alanslzrr/financial-intelligence-lab/actions/workflows/ci.yml)
![Python 3.11](https://img.shields.io/badge/python-3.11-blue)
![Next.js 16](https://img.shields.io/badge/next.js-16-black)
[![Licence: MIT](https://img.shields.io/badge/licence-MIT-green)](LICENSE)

**An investment plan with its reasons, and the evidence of what each model really adds.**

[Project presentation](https://alansalazar.com/projects/financial-intelligence-lab/1)

This project comes from the need to know whether news analysis and prediction models improve an investment decision or only make it more complex. Its main value is a measured answer: it builds the monthly plan, explains it and measures the contribution of every part, including those that add nothing.

The system combines news sentiment, return forecasts and constrained optimisation, together with the experiments that measure what each part contributes. Signals of this kind are usually evaluated in isolation; this project evaluates them inside one monthly rebalancing process, against simple baselines, on 52 stocks and two out-of-sample years. A web application exposes the signals, the optimiser and written explanations of each plan.

**Technologies:** Python, PyTorch, Hugging Face Transformers (FinBERT), torchvision (ViT-B/16), TimesFM, OR-Tools CP-SAT, scikit-learn, FastAPI, SQLAlchemy, PostgreSQL, Celery, Redis, Next.js, React, OpenAI Responses API, Docker Compose, GitHub Actions.

**Result.** The full pipeline has the highest Sharpe ratio of the experiment, 1.38 against 0.61 for an equal-weight portfolio, but the difference is **not statistically significant** (95% confidence interval from -0.37 to 1.84, p = 0.17). The learned models for returns, volatility and volatility regimes **do not improve on the best simple baseline**. The measurable gain comes from the constraint solver: every rebalance is feasible, and mean monthly turnover falls from 131% to 35%.

<p align="center">
  <img src="resources/datasets/ablation/fig_sharpe_ci.png" alt="Sharpe ratio of two baselines and five pipeline variants with 95% bootstrap confidence intervals; all intervals overlap and include zero" width="720">
</p>
<p align="center"><em>Annualised Sharpe ratio, 3 January 2022 to 29 December 2023. All intervals overlap and all include zero.</em></p>

## Results

The universe has 52 stocks in 10 sectors, with daily prices from January 2020 to March 2025 and 158,617 news articles from 2020 to 2023 ([metadata](resources/datasets/metadata/experiment_metadata.json)). Unless stated otherwise, the figures refer to the out-of-sample period of 501 trading days in 2022 and 2023.

| Component | Metric | Result | Baseline | Improves on the baseline |
|---|---|---:|---:|---|
| [Sentiment signal](#sentiment) (FinBERT) | Information coefficient, best of 12 tests | 0.0245 | 0 | Not established |
| [Return forecast](#return-prediction) (LSTM) | RMSE, 5-day return | 0.0826 | 0.0696, forecast of zero | **No** |
| [Volatility forecast](#volatility) (ViT and LSTM) | RMSE, 5-day volatility | 0.00672 | 0.00616, HAR-RV | **No** |
| [Regime detection](#regime-detection) (CNN) | AUROC | 0.610 | 0.717, HAR with logistic regression | **No** |
| [Full pipeline](#ablation) (V4) | Sharpe ratio | 1.38 | 0.61, equal weight | Not significant |
| [Constraint solver](#portfolio-optimiser) (CP-SAT) | Mean monthly turnover, seed 42 | 34.8% | 131.1%, same signals without solver | Yes |

### Ablation

Each variant rebalances once a month, 24 times in total. The search is stochastic, so V1 to V5 are averages over 30 random seeds.

| Variant | Signals | Solver | Sharpe | 95% interval | Volatility | Maximum drawdown |
|---|---|---|---:|---:|---:|---:|
| B0 | Equal weight, monthly | No | 0.61 | -0.70 to 2.01 | 25.20% | -25.85% |
| B1 | Buy and hold | No | 0.58 | -0.66 to 1.93 | 22.52% | -22.23% |
| V1 | Momentum | Yes | 0.91 | -0.64 to 2.48 | 23.36% | -20.93% |
| V2 | Momentum and sentiment | Yes | 1.30 | -0.12 to 2.88 | 19.95% | -16.77% |
| V3 | Momentum and LSTM forecast | Yes | 0.93 | -0.50 to 2.39 | 19.44% | -17.22% |
| **V4** | All three | Yes | **1.38** | -0.03 to 2.96 | 18.60% | -15.58% |
| V5 | All three | No | 1.13 | -0.21 to 2.52 | 18.12% | -15.97% |

Mean difference in Sharpe ratio (first variant minus second) over 10,000 circular block bootstrap draws with blocks of 22 days. The means can differ slightly from the subtraction of the values above:

| Comparison | Question | Difference | 95% interval | p |
|---|---|---:|---:|---:|
| V4 - B0 | Does the pipeline beat equal weight? | +0.77 | -0.37 to 1.84 | 0.17 |
| V4 - B1 | Does it beat buy and hold? | +0.80 | -0.17 to 1.73 | 0.10 |
| V2 - V1 | Does sentiment add value? | +0.40 | -0.84 to 1.77 | 0.55 |
| V3 - V1 | Does the LSTM forecast add value? | +0.03 | -1.30 to 1.33 | 0.96 |
| V4 - V1 | Do both signals together add value? | +0.49 | -0.89 to 1.90 | 0.48 |
| V4 - V5 | Does the solver improve the Sharpe ratio? | +0.27 | -0.61 to 1.26 | 0.58 |

**No comparison is significant at the 5% level.** Of the two added signals, sentiment has the larger point estimate and the contribution of the LSTM forecast is close to zero. V4 also has a tighter turnover cap than V1 to V3 (30% against 50%), so its comparison with V1 does not isolate the signals. Transaction costs are not included.

Source: [bootstrap_results.json](resources/datasets/ablation/bootstrap_results.json), [paper_table.json](resources/datasets/ablation/paper_table.json) and [notebook 05](notebooks/05_ablation_experiment.ipynb).

### Portfolio optimiser

The figures in this section refer to random seed 42, the only one with a stored rebalancing log. The mean turnover includes the first purchase.

CP-SAT found a feasible portfolio in all 96 rebalances of V1 to V4 and proved optimality in 94 of them within the limit of 2 seconds. V5 uses the same signals as V4 but only clips and renormalises the weights: it holds up to 40 assets, against a limit of 20, and its turnover never falls below 90% per month.

<p align="center">
  <img src="resources/datasets/ablation/fig_turnover.png" alt="Monthly turnover of V4 and V5; after the first month V4 stays at about 30% or below while V5 ranges from 91% to 180%" width="820">
</p>
<p align="center"><em>Two-way turnover per rebalance, random seed 42. The first purchase is exempt from the limit, which is 30% for V4; the dashed line marks the 50% used by V1 to V3.</em></p>

Source: [csp_validation.json](resources/datasets/optimization/csp_validation.json), [rebalancing_log.json](resources/datasets/optimization/rebalancing_log.json), [optimization_metrics.json](resources/datasets/optimization/optimization_metrics.json) and [notebook 03](notebooks/03_portfolio_optimization.ipynb).

### Sentiment

| FinBERT classification | Samples | Accuracy | Weighted F1 | Majority class |
|---|---:|---:|---:|---:|
| Financial PhraseBank, full agreement | 2,264 | 97.2% | 97.2% | 61.4% |
| FiQA-2018, balanced sample | 150 | 56.7% | 56.2% | 33.3% |

FinBERT was fine-tuned on Financial PhraseBank, so the first row only confirms that the model is loaded correctly. The second row is the independent check.

As a predictor of returns, sentiment was tested over 2020 to 2023 with 12 combinations of aggregation and horizon. The largest information coefficient is 0.0245 (extreme days, 5-day horizon, p = 0.023), the only one that meets the criterion set in the notebook: above 0.02 with p below 0.05. None of the 12 p-values passes a Bonferroni threshold of 0.0042, and the coefficients of the plain daily score lie between -0.001 and 0.003.

Source: [validation_fpb.json](resources/datasets/sentiment/validation_fpb.json), [validation_fiqa.json](resources/datasets/sentiment/validation_fiqa.json), [signal_quality.json](resources/datasets/sentiment/signal_quality.json) and [notebook 01](notebooks/01_sentiment_exploration.ipynb).

### Return prediction

Walk-forward forecasts of the 5-day return, with monthly retraining of the LSTM:

| Model | RMSE | MAE | Directional accuracy | Forecasts |
|---|---:|---:|---:|---:|
| **Forecast of zero** (always up, for direction) | **0.0696** | **0.0463** | **51.42%** | 26,052 |
| ARIMA(5,1,0) | 0.0696 | 0.0463 | 34.35% | 26,052 |
| TimesFM 2.5, zero-shot | 0.0710 | 0.0473 | 48.75% | 26,052 |
| LSTM used in the pipeline | 0.0826 | 0.0568 | 50.81% | 26,052 |
| LSTM with tuned hyperparameters | 0.0908 | 0.0635 | 49.64% | 25,885 |
| Return of the last 5 days | 0.0990 | 0.0665 | 50.55% | 26,052 |

The LSTM has a lower error than repeating the last return, and a higher error than ARIMA, TimesFM and a constant forecast of zero. Its directional accuracy does not differ significantly from repeating the last return (McNemar, p = 0.56) and is below the share of periods with a positive return. ARIMA is accurate because it forecasts almost no change; 31.7% of its forecasts are exactly zero and count as wrong for direction.

Source: [validation_metrics.json](resources/datasets/predictions/validation_metrics.json) and [notebook 02](notebooks/02_price_prediction.ipynb). The first row is computed from the column `actual_return_5d` of [predictions_lstm.parquet](resources/datasets/predictions/predictions_lstm.parquet).

### Volatility

Forecast of the mean Parkinson volatility over the next 5 days, 5,251 forecasts:

| Model | RMSE | MAE | R² |
|---|---:|---:|---:|
| **HAR-RV**, linear regression on past volatility | **0.00616** | **0.00382** | **0.774** |
| LSTM | 0.00658 | 0.00390 | 0.742 |
| LSTM with ViT embedding of a wavelet scalogram | 0.00672 | 0.00396 | 0.731 |
| Mean of the last 5 days | 0.00694 | 0.00433 | 0.714 |

HAR-RV is best on every metric, and adding the image branch makes the LSTM worse. For this reason the application serves HAR-RV.

Source: [vol_metrics.json](resources/datasets/vision/vol_metrics.json) and [notebook 04](notebooks/04_volatility_prediction.ipynb).

### Regime detection

Detection of high-volatility periods, defined as future volatility above the 75th percentile of each stock in the training data. The test covers 5,200 samples over eight quarters.

| Model | AUROC | F1 | Balanced accuracy | Brier score |
|---|---:|---:|---:|---:|
| CNN on scalograms | 0.610 | 0.444 | 0.563 | 0.220 |
| **HAR features with logistic regression** | **0.717** | **0.537** | **0.667** | 0.237 |

The logistic regression has the higher AUROC in seven of the eight quarters. The CNN has the lower Brier score, but a constant forecast of the base rate (28.4%) would score 0.203, better than both. The pooled F1 and balanced accuracy of the logistic regression use a threshold chosen on the test samples; AUROC does not depend on it.

Source: [test_metrics.json](resources/datasets/vision/regime_module/test_metrics.json), [test_predictions.parquet](resources/datasets/vision/regime_module/test_predictions.parquet) and [notebook 06](notebooks/06_visual_regime_module.ipynb).

## Architecture

The repository has two layers. The notebooks define the protocol and write the stored results. The application reuses the data, weights and settings that come out of them, and does not repeat the experiments on request.

```mermaid
flowchart TB
    subgraph Research["Research layer: notebooks"]
        direction LR
        N0["00 Data<br/>prices, news, macro"] --> N1["01 Sentiment<br/>FinBERT"]
        N0 --> N2["02 Returns<br/>LSTM, ARIMA, TimesFM"]
        N0 --> N4["04 Volatility<br/>HAR-RV, LSTM, ViT"]
        N1 --> N3["03 Optimiser<br/>genetic search and CP-SAT"]
        N2 --> N3
        N3 --> N5["05 Ablation<br/>block bootstrap"]
        N4 --> N6["06 Regimes<br/>CNN"]
    end
    Research --> Files[("resources/ and ml_models/<br/>data, metrics, LSTM weights")]
    Files --> Application
    subgraph Application["Application layer"]
        direction LR
        UI["Next.js interface"] --> API["FastAPI<br/>/api/v1"]
        API --> Services["Services<br/>sentiment, forecast, optimiser,<br/>rebalancing, opportunities"]
        Services --> DB[("PostgreSQL")]
        Services --> Market["Alpha Vantage, Twelve Data,<br/>Finnhub"]
        Services --> LLM["OpenAI Responses API<br/>written explanations"]
    end
```

Celery workers for long tasks, Redis and Flower are part of the Compose file. The API runs its work in the request and does not enqueue tasks yet.

## Method

1. **Data.** Prices and fundamentals come from Yahoo Finance, news from [FNSPID](https://huggingface.co/datasets/Zihan1004/FNSPID) and eight macroeconomic series from FRED. The universe contains 52 stocks selected from a manually chosen watchlist of about 120 tickers, each with at least 500 articles between 2020 and 2023. In total, 606 tickers of the dataset reach that threshold ([coverage](resources/datasets/metadata/fnspid_coverage.csv)).
2. **Sentiment.** FinBERT scores 163,099 headlines, a total that includes the articles filed under the second Alphabet share class. Scores are averaged per stock and day; days without news stay empty.
3. **Return forecast.** One LSTM per stock uses the last 60 days. Training samples whose 5-day label reaches the test month are removed.
4. **Optimisation.** The signals are 20-day momentum, 30-day mean sentiment and the latest forecast, standardised across stocks. A genetic algorithm written in NumPy (population 200, up to 300 generations) maximises the ratio between the combined signal and portfolio risk, with a Ledoit-Wolf covariance over 252 days. CP-SAT then finds the closest portfolio that meets all limits: at most 25% per asset, at least 3% if held, 40% per sector, 20 assets and a turnover cap.
5. **Evaluation.** Signal weights and the turnover cap of V4 were chosen on data before 2022 from [570 combinations](resources/datasets/optimization/signal_weight_grid.csv): momentum 0.35, sentiment 0.60, forecast 0.05 and a cap of 30%. The ablation resamples days and random seeds together.

### Written explanations

The language model does not choose weights. The optimiser runs first, and deterministic rules decide which options the model can select:

- **Rebalancing report.** A bias check, a timing decision per stock and a counter-argument run in parallel; a final step writes the report. Rules define the allowed decisions for each stock. A choice outside that set is replaced and recorded as an override, and the model cannot add stocks.
- **Opportunity Scout.** A fixed formula scores each stock on technical, forecast, sentiment, fundamental, news and risk components. The model writes the reasoning for the shortlist only and answers questions from the stored snapshot of the run.
- **Failure.** Malformed or missing replies fall back to the result of the rules.

## Application

![Rebalancing page with the recommended action Review, the Sharpe ratio before and after, eleven actions and a turnover warning](demo/assets/rebalancing-1-overview.png)

*Explained rebalancing plan, April 2026. The turnover warning, 0.300144 against a limit of 0.300000, was a rounding error in the optimiser that has since been corrected.*

![Breakdown for PEP with a score of 0.23, six score components, the market snapshot and the written reasoning](demo/assets/opportunity-scout-3-pep-breakdown.png)

*Opportunity Scout, breakdown of one stock: score by component, the snapshot used and the written reasoning.*

The [demonstration guide](demo/README.md) describes every page.

The API also covers accounts, portfolios, operations and market data. Four groups of routes have no page in the interface: volatility, written analyses, the stored ablation results and the status of background tasks.

## Repository structure

```text
financial-intelligence-lab/
├── .github/workflows/ci.yml     backend and frontend checks
├── backend/
│   ├── app/
│   │   ├── api/v1/              routes by domain
│   │   ├── services/            business logic; llm/ explanations, opportunity/ scoring
│   │   ├── ml/                  optimiser, LSTM runtime, FinBERT, indicators
│   │   ├── vision/              scalograms, ViT embeddings, HAR-RV
│   │   ├── clients/             market data, news and OpenAI
│   │   ├── models/, schemas/, repositories/
│   │   └── tasks/               Celery tasks
│   ├── alembic/                 database migrations
│   └── tests/
├── frontend/src/                Next.js pages, components and data hooks
├── notebooks/                   experiments 00 to 06, executed; deprecated/ holds a discarded one
├── ml_models/lstm/              LSTM weights, one set per stock
├── resources/                   datasets, metrics and figures
├── config/                      environment template and API keys
├── demo/                        captures of the application
└── docker-compose.yml
```

## Getting started

Requirements: Docker with Compose, Python 3.11 and Node.js 20 or later (CI uses 24). No API key is needed to start: portfolios, forecasts, optimisation and rebalancing work with the stored files.

```bash
git clone https://github.com/alanslzrr/financial-intelligence-lab.git
cd financial-intelligence-lab
cp config/.env.example config/.env
cp frontend/.env.example frontend/.env.local
openssl rand -hex 32                # copy the output to SECRET_KEY in config/.env
docker compose up -d db redis
```

Backend, at `http://localhost:8000` with the API reference in `/docs`:

```bash
cd backend
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
alembic upgrade head
uvicorn main:app --reload
```

Interface, at `http://localhost:3000`, from another terminal:

```bash
cd frontend
npm ci
npm run dev
```

[SETUP.md](SETUP.md) covers the complete stack in Docker and the Celery worker. [config/README.md](config/README.md) lists the variables and explains how to obtain each key.

The notebooks have their own dependencies in [`notebooks/requirements.txt`](notebooks/requirements.txt). They are stored with their outputs; running them again downloads the 23 GB FNSPID file and needs a FRED key.

## Testing

The backend suite runs without a network connection, a database server, a GPU or API keys. It uses in-memory SQLite, stubbed language model replies, and the price files and LSTM weights stored in this repository.

```bash
cd backend
ruff check .
pytest --cov
```

The frontend is checked with the linter, the type checker and a production build:

```bash
cd frontend
npm run lint
npx tsc --noEmit
npm run build
```

The [CI workflow](.github/workflows/ci.yml) runs both on every pull request and on every push to `main`.

The backend suite has 294 tests and covers 80% of the backend code, counting statements and branches. Two tests are marked as expected failures: they document that the price cache measures its age from the trading date and not from the time of the request. The suite does not cover the Alembic migrations, PostgreSQL-specific behaviour, the Celery tasks, or FinBERT and ViT inference. The interface has no automated tests. To check the Alpha Vantage and OpenAI keys with real requests, see [`config/README.md`](config/README.md#checking-the-keys).

## Limitations

- **One test period.** Two years and 24 rebalances give wide intervals. The ablation cannot detect differences of the size observed.
- **No transaction costs.** Commissions, spreads and market impact are not modelled, and the Sharpe ratio uses a risk-free rate of zero.
- **Selection bias.** The stocks come from a manually chosen watchlist filtered by news coverage in 2020 to 2023, which includes the test period, and all of them were still listed in March 2025.
- **Dependence on the random seed.** The Sharpe ratio of V4 has a standard deviation of 0.25 between seeds, and that of V1 0.34. With seed 42 alone, V4 (1.08) is below V1 (1.47) and V2 (1.83).
- **Weight of the forecast not identified.** The LSTM forecasts begin in January 2022, so this signal was zero in the period used to choose the weights. The value of 0.05 is not supported by data.
- **Possible leakage.** Notebooks 04 and 06 do not remove training samples whose 5-day target reaches the test quarter. News carries a date without a time, so headlines published after the close count as known on that day.
- **Overlapping returns.** The tests of sentiment and forecast accuracy treat overlapping 5-day and 10-day returns as independent, which makes their p-values optimistic.
- **Application and experiment differ.** The application uses one seed, a smaller genetic search (population 120, up to 120 generations) and a different objective, which adds the historical mean return and penalties for risk, concentration and turnover. It displays the LSTM forecast, although a forecast of zero has a lower error.
- **Unfinished tasks.** The two Celery tasks for data ingestion are placeholders.

## Documentation

| Topic | Document |
|---|---|
| Installation, Docker and Celery | [SETUP.md](SETUP.md) |
| Environment variables and API keys | [config/README.md](config/README.md) |
| Pages of the application, with captures | [demo/README.md](demo/README.md) |
| Interface development | [frontend/README.md](frontend/README.md) |
| Data, models and external services | [resources/README.md](resources/README.md) |

| Notebook | Content |
|---|---|
| [00](notebooks/00_data_ingestion.ipynb) | Universe selection and download of prices, news, macroeconomic data and fundamentals |
| [01](notebooks/01_sentiment_exploration.ipynb) | FinBERT validation and sentiment as a predictor of returns |
| [02](notebooks/02_price_prediction.ipynb) | Return forecasts and statistical comparison with the baselines |
| [03](notebooks/03_portfolio_optimization.ipynb) | Genetic search, CP-SAT repair, weight selection and rebalancing |
| [04](notebooks/04_volatility_prediction.ipynb) | Volatility forecasts with HAR-RV, LSTM and scalogram embeddings |
| [05](notebooks/05_ablation_experiment.ipynb) | Ablation with bootstrap intervals |
| [06](notebooks/06_visual_regime_module.ipynb) | High-volatility regimes; separate from the portfolio pipeline |

## Licence and authorship

Developed by Alan Salazar. The code is released under the [MIT Licence](LICENSE).

Data, pre-trained models and external services keep their own terms. FNSPID (Dong, Fan and Peng, KDD 2024) and the FinBERT weights do not allow commercial use. Sources and licences are listed in [resources/README.md](resources/README.md).
