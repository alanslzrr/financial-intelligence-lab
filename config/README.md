# Config

All environment variables live in `config/.env`. this file is git-ignored because it contains api keys and secrets.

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
FRED_API_KEY=

# redis / celery
REDIS_URL=redis://localhost:6379/0
CELERY_BROKER_URL=redis://localhost:6379/0
CELERY_RESULT_BACKEND=redis://localhost:6379/1

# ml config
ML_MODELS_PATH=./ml_models
DATASETS_PATH=./resources/datasets

# app
ALLOWED_ORIGINS=http://localhost:3000,http://localhost:8000
DEBUG=True
ENVIRONMENT=development
```

## where to get the api keys

| api | registration | free tier |
|-----|-------------|-----------|
| alpha vantage | https://www.alphavantage.co/support/#api-key | 25 calls/day |
| finnhub | https://finnhub.io/register | 60 calls/min |
| fred | https://fred.stlouisfed.org/docs/api/api_key.html | 120 calls/min |
| openai | https://platform.openai.com/api-keys | pay as you go |

