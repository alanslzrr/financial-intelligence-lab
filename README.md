# Financial Intelligence Lab

[![CI](https://github.com/alanslzrr/financial-intelligence-lab/actions/workflows/ci.yml/badge.svg)](https://github.com/alanslzrr/financial-intelligence-lab/actions/workflows/ci.yml)

For this project, I decided to focus on how AI could enter a financial workflow in a way that was not only analytical, but also useful for portfolio decisions.

I started by reading recent research on AI, LLMs, and financial prediction systems. A pattern that appeared again and again was that many papers reported interesting signals, but still left clear gaps between analysis and action. Some systems were strong at sentiment, others at forecasting, others at portfolio optimization, but they were usually studied as separate pieces.

From there, I decided that the project should focus on trying to close some of those gaps with the tools and methods I saw during the courses. The first goal was to test those ideas in notebooks in a controlled way. The second goal, if the work reached a good enough point, was to move the useful parts into a more usable FastAPI application and see how they behaved in a product oriented setting.

## Overview

This repository has two connected layers.

The first one is the research layer. It lives in the notebooks and is where I define the experiment setup, build the signals, compare baselines, and measure what seems useful and what does not.

The second one is the application layer. It lives in the backend and frontend and is where I try to bring the validated logic into a structure that looks more like a real product.

Because of that, I do not treat the notebooks and the app as the same thing. The notebooks are the controlled environment. The FastAPI app is the product oriented layer that grows from those results.

## How I Framed the Project

The main idea of the repository is:

I wanted to study whether different financial signals could be combined into one portfolio decision pipeline instead of being evaluated only in isolation.

I also wanted portfolio decisions to be grounded in formal constraints, not only in soft recommendations or descriptive outputs.

So the project gradually took this shape.

1. Build the data and experiment setup
2. Evaluate sentiment and prediction signals in notebooks
3. Connect those signals to portfolio optimization and rebalancing
4. Measure the integrated pipeline with an ablation experiment
5. Bring the useful parts into a FastAPI based application

## Repository Strategy

I organized the repository by role.

- `notebooks/` contains the experimental workflow
- `backend/` contains the FastAPI services and product logic
- `frontend/` contains the dashboard and user flows
- `resources/` stores cached datasets, figures, and experiment outputs

This structure helps me keep a clear separation between research work and application work.

In the notebooks, I can control the protocol, the baselines, the metrics, and the saved outputs.

In the application layer, I can expose those ideas through services, tasks, and user facing flows without pretending that the app itself is the whole experiment.

## Notebook Roadmap

The notebooks are the main research path of the project.

| Notebook | Purpose | Main output | Status |
|---|---|---|---|
| `00_data_ingestion.ipynb` | Build the experiment universe and collect public data | Prices, news, macro data, metadata | Complete |
| `01_sentiment_exploration.ipynb` | Evaluate FinBERT sentiment as a possible portfolio signal | Aggregated sentiment series and validation metrics | Complete |
| `02_price_prediction.ipynb` | Train and test per ticker return prediction models | Forecast outputs and benchmark comparisons | Complete |
| `03_portfolio_optimization.ipynb` | Build the optimizer with GA and CP SAT repair | Rebalancing outputs and portfolio metrics | Complete |
| `04_volatility_prediction.ipynb` | Explore the visual module through volatility forecasting | Volatility forecasts and baseline comparison | Complete |
| `05_ablation_experiment.ipynb` | Measure the integrated system with statistical testing | Bootstrap results, final comparisons, figures | Complete |
| `06_visual_regime_module.ipynb` | Extend the visual line into volatility regime detection | Regime predictions and HAR-logistic comparison | Complete |

In practice, the notebooks are where the project becomes concrete. Notebooks 00 to 05 are the central portfolio pipeline. Notebook 06 is a visual extension that helps close the computer vision part of the work, but it does not feed into the portfolio ablation.

## From Research to Product

I did not want to begin from the API and only later ask whether the logic made sense. I preferred to work in the opposite direction.

First, I used notebooks to test ideas, compare alternatives, and save outputs. After that, I moved the parts that looked useful into a FastAPI backend and a frontend demo.

That is why I read the backend as a productized layer of the notebook work, not as the source of the research claims.

### What is already exposed in the backend

- Sentiment analysis
- Price prediction
- Rebalancing logic
- Portfolio analysis
- Volatility runtime
- Auth, portfolios, operations, and market data

## Current Product Surface

The application layer is there to make the project easier to inspect and demonstrate.

| Area | Status | Notes |
|---|---|---|
| Auth | Active | Register, login, refresh, logout |
| Users | Active | Profile and account flows |
| Portfolios | Active | CRUD and portfolio detail |
| Operations | Active | Operation tracking |
| Market data | Active | Search and pricing |
| Sentiment | Active | Symbol and portfolio sentiment |
| Prediction | Active | Forecast runtime used by the app |
| Rebalancing | Active | Constrained rebalancing plans |
| Analysis | Active | AI assisted summaries |
| Volatility | Experimental | Runtime exists in backend, but it is not part of the main demo flow |
| Documents / OCR | Legacy | Abandoned research path; kept only as project context, not as an active module |

## Tech Stack

| Layer | Tools |
|---|---|
| Backend | Python 3.11, FastAPI, SQLAlchemy, Alembic, PostgreSQL, Pydantic |
| Frontend | Next.js, React Query, shadcn, Recharts |
| ML and optimization | FinBERT, LSTM, OR Tools, ViT, CWT |
| Task queue | Celery, Redis |
| Data sources | yfinance, FNSPID, FRED, Alpha Vantage, Finnhub |

## License

The source code in this repository is licensed under the MIT License. See the
`LICENSE` file for details.

Datasets, pre-trained models, APIs, and other third-party resources referenced
or cached by this project are not automatically covered by the repository
license unless explicitly stated. Their use remains subject to the original
licenses and terms from their respective providers.


## Getting Started

Start the core services

```bash
docker compose up -d db redis
```

Run the backend

```bash
cd backend
pip install -r requirements.txt
alembic upgrade head
uvicorn main:app --reload
```

Run the worker in another terminal

```bash
cd backend
celery -A app.core.celery_app:celery_app worker -Q default,ml,ingestion -l info
```

If you want the backend stack in Docker

```bash
docker compose up -d
```

This starts PostgreSQL, Redis, the FastAPI backend, Celery workers, and Flower.
I keep the frontend outside this compose file so it stays easy to run and inspect
with the normal Next.js workflow:

```bash
cd frontend
npm install
npm run dev
```

The backend container runs `alembic upgrade head` before starting the API, so a
fresh local database gets the same schema as the application models.

## Testing

The backend suite runs without a network connection, a database server, a GPU or
API keys. It uses in-memory SQLite, stubbed language model replies, and the price
files and LSTM weights stored in this repository.

```bash
cd backend
pip install -r requirements-dev.txt
ruff check .
pytest --cov
```

The frontend is checked with the linter, the type checker and a production build:

```bash
cd frontend
npm ci
npm run lint
npx tsc --noEmit
npm run build
```

The CI workflow runs both on every pull request and on every push to `main`.

The suite does not cover the Alembic migrations, PostgreSQL-specific behaviour,
the Celery tasks, or FinBERT and ViT inference. Two tests are marked as expected
failures: they document that the price cache measures its age from the trading
date and not from the time of the request. To check the Alpha Vantage and OpenAI
keys with real requests, see [`config/README.md`](config/README.md#checking-the-keys).

## What The App Layer Is And Is Not

The notebooks are the source of the experimental claims. They define the walk
forward protocol, the ablation variants, the bootstrap tests, and the figures.

The backend and frontend are the product oriented layer. I kept this as a runtime
layer that exposes the useful parts of the notebook work through an API and a
dashboard. It does not rerun the full notebook 03 grid search or notebook 05
bootstrap on request. The `/api/v1/ablation/results` endpoint serves the cached
notebook artifacts so the app and the paper read the same numbers.

The strongest result is operational rather than inferential. V4 has the best
point-estimate Sharpe in the experiment, but the nested bootstrap does not prove
a statistically significant Sharpe improvement at the 5% level. The CSP layer is
kept because it makes recommendations feasible and controls turnover. The LSTM
forecasting module is methodologically useful, but its empirical contribution is
small in this universe. The visual volatility line remains experimental; the
runtime endpoint serves the HAR-RV path because that is the stronger baseline in
the notebooks.

## Notes on Scope

This repository includes both the research path and the application path.

Because of that, not every notebook result appears as a finished user facing feature, and not every backend route should be read as a final research claim.

What I try to keep consistent here is the direction of the work. First, use notebooks to understand what is worth keeping. Then, move those useful parts into an application architecture that is easier to use, inspect, and present.
