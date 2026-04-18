# Config

Backend environment variables live in `config/.env`. this file is git-ignored because it contains api keys and secrets. The frontend keeps browser-facing variables in `frontend/.env.local`.

## How to set it up

Copy this template and fill in your values:

```env
# database
DATABASE_URL=postgresql://user:password@localhost:5432/portfolio_db

# security
SECRET_KEY=your-secret-key

# external apis (optional -- the app runs without them)
ALPHA_VANTAGE_API_KEY=
OPENAI_API_KEY=
FINNHUB_API_KEY=
TWELVE_DATA_API_KEY=

# redis / celery (required in docker compose, optional locally)
REDIS_URL=redis://localhost:6379/0
CELERY_BROKER_URL=redis://localhost:6379/0
CELERY_RESULT_BACKEND=redis://localhost:6379/1

# confg filesystem roots used by backend/app/core/paths.py
RESOURCES_ROOT=./resources
ML_MODELS_ROOT=./ml_models

# legacy names kept only for older local scripts
ML_MODELS_PATH=./ml_models
DATASETS_PATH=./resources/datasets

# optimizer tuning (optional — defaults target api latency)
# notebook 03 runs a "full" GA at 300/200/50 for experiment validation;
# the backend defaults below are the "fast" GA tuned for live endpoints.
OPTIMIZATION_GENERATIONS=120
OPTIMIZATION_POPULATION=120
OPTIMIZATION_PATIENCE=25
OPTIMIZATION_RANDOM_SEED=42

# app (required)
ALLOWED_ORIGINS=http://localhost:3000,http://localhost:8000
DEBUG=True
ENVIRONMENT=development
```

## where to get the api keys

| api | registration | free tier |
|-----|-------------|-----------|
| alpha vantage | https://www.alphavantage.co/support/#api-key | 25 calls/day |
| finnhub | https://finnhub.io/register | 60 calls/min |
| fred (notebook only) | https://fred.stlouisfed.org/docs/api/api_key.html | 120 calls/min |
| openai | https://platform.openai.com/api-keys | pay as you go |

## path variables

The runtime services resolve datasets and model artifacts through
`RESOURCES_ROOT` and `ML_MODELS_ROOT`. `DATASETS_PATH` and `ML_MODELS_PATH`
are still accepted by settings for older scripts, but they are not the canonical
path controls for the FastAPI services.
