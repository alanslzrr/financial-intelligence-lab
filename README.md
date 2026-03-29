# Financial Intelligence Lab

The goal of this project is to build an investment portfolio management platform that integrates four AI modules: sentiment analysis, price prediction, document extraction and portfolio rebalancing. Each module works independently but they all feed into the same decision pipeline, so we can measure which signals actually improve portfolio performance through ablation experiments.

## What we are building

- **Sentiment Analysis** -- FinBERT scores on financial news per asset
- **Price Prediction** -- LSTM/TFT forecasts with confidence intervals
- **Document Extraction** -- OCR pipeline for financial documents (invoices, statements)
- **Portfolio Rebalancing** -- Intelligent agent (perceive, reason, act) with CSP solver
- **Ablation Experiment** -- Measure each module's real contribution to portfolio returns

---

## Architecture

Once we configured our infrastructure and defined the backbone of the project, we proceed with the implementation. The idea behind the architecture is simple: we separate everything into layers so each part does one thing and we never have to rewrite code when we add a new AI module. The API receives requests, the service layer handles the business logic, and the repository layer talks to the database. For anything that takes time (running FinBERT, training an LSTM, processing a document with OCR), we send it to Celery through Redis so the API never blocks. Every AI module writes its results to its own table but they all connect back to a central `financial_events` table, which is the spine of the whole system. We chose this event-centric approach because it lets us track what triggered each signal and later run ablation experiments to measure which module actually contributes to better portfolio decisions.

```
Request --> API Router --> Service --> Repository --> PostgreSQL
                |
        Celery Task (async) --> Redis Broker --> Worker (ml/default/ingestion)
```

- **API Layer** (`app/api/v1/`): Versioned REST endpoints grouped by domain
- **Service Layer** (`app/services/`): Orchestration and business rules
- **Repository Layer** (`app/repositories/`): Data access with SQLAlchemy
- **Models** (`app/models/`): ORM models with UUID primary keys and Decimal for money
- **Schemas** (`app/schemas/`): Pydantic validation for requests and responses
- **Tasks** (`app/tasks/`): Celery tasks split into three queues -- `ml` for heavy models, `default` for rebalancing, `ingestion` for data downloads
- **ML / Vision / Agents** (`app/ml/`, `app/vision/`, `app/agents/`): The actual AI logic

---

## Stack

- **Backend:** Python 3.11, FastAPI, SQLAlchemy 2, Alembic, PostgreSQL, Pydantic 2
- **Task Queue:** Celery 5.4 with Redis as broker and result backend
- **Auth:** JWT access + refresh tokens, bcrypt
- **AI Modules:** FinBERT (sentiment), LSTM (prediction), PaddleOCR/Tesseract (documents), OR-Tools (rebalancing)
- **Data Sources:** Alpha Vantage, Finnhub, FRED, OpenAI
- **Frontend:** Next.js

---

## Database

The core tables (`users`, `portfolios`, `assets`, `operations`, `analyses`) were already in place. We added six new tables for the AI modules:

| Table | What it stores |
|-------|---------------|
| `financial_events` | Central event log -- every signal, upload or trigger creates an event here |
| `sentiment_scores` | FinBERT scores linked to an asset and optionally to an event |
| `predictions` | LSTM/TFT price forecasts with model name, horizon and confidence |
| `rebalancing_recommendations` | Recommended weights, trades, constraints and Sharpe comparison |
| `document_extractions` | OCR results with processing status and extraction metrics |
| `task_tracking` | Celery task status visible from the API without depending on Redis |

---

## Getting Started

We need PostgreSQL and Redis running. The easiest way is with Docker Compose. For environment variables and API keys, check `config/README.md`.

```bash
# start database and redis
docker compose up -d db redis

# install backend dependencies
cd backend
pip install -r requirements.txt

# run the database migration
alembic upgrade head

# start the API
uvicorn main:app --reload

# in another terminal, start the celery worker
celery -A app.core.celery_app:celery_app worker -Q default,ml,ingestion -l info
```

Or if you want everything at once:

```bash
docker compose up -d
```

This starts PostgreSQL, Redis, the API, three Celery workers and Flower for monitoring at `http://localhost:5555`.

---

## API

Interactive docs at `http://localhost:8000/docs`

| Domain | Key endpoints |
|--------|---------------|
| Auth | register, login, refresh, logout |
| Users | profile, password change |
| Portfolios | CRUD, positions |
| Operations | buy, sell, history, stats |
| Market | asset search, current/historical prices |
| Analysis | AI analysis per asset or portfolio |
| Sentiment | sentiment scores per symbol or portfolio |
| Prediction | price forecasting per symbol |
| Rebalancing | portfolio rebalancing recommendations |
| Documents | upload and OCR extraction |
| Tasks | check status of any async task by task_id |

---

## Notebooks

We use the `notebooks/` folder to experiment with each AI module before integrating it into the backend:

1. `01_sentiment_exploration.ipynb` -- FinBERT sentiment analysis
2. `02_agent_rebalancing.ipynb` -- Rebalancing agent demo
3. `03_price_prediction.ipynb` -- LSTM price prediction
4. `04_portfolio_optimization.ipynb` -- Portfolio optimization
5. `05_ocr_documents.ipynb` -- OCR document processing
6. `06_integration_demo.ipynb` -- End-to-end integration

Notebooks have their own `requirements.txt` with the ML dependencies.

---

## Project Structure

```
financial-intelligence-lab/
├── backend/
│   ├── main.py
│   ├── alembic/              # database migrations
│   ├── app/
│   │   ├── api/v1/           # routers by domain
│   │   ├── services/         # business logic
│   │   ├── repositories/     # data access
│   │   ├── models/           # SQLAlchemy ORM
│   │   ├── schemas/          # Pydantic validation
│   │   ├── tasks/            # Celery async tasks
│   │   ├── clients/          # external API wrappers
│   │   ├── ml/               # ML models (LSTM, optimizer)
│   │   ├── vision/           # OCR engine
│   │   ├── agents/           # rebalancing agent
│   │   └── core/             # config, database, security, celery
│   └── requirements.txt
├── frontend/                 # Next.js dashboard
├── notebooks/                # experimentation notebooks
├── resources/datasets/       # downloaded data (prices, news, macro)
├── ml_models/                # trained model files
├── config/                   # environment variables and API keys
└── docker-compose.yml        # full stack orchestration
```
