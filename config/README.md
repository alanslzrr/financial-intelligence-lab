# Configuration

The backend reads its variables from `config/.env`, which is excluded from Git because it contains keys. The frontend reads `frontend/.env.local`, whose values are visible in the browser.

## Setup

Copy both templates from the root of the repository:

```bash
cp config/.env.example config/.env
cp frontend/.env.example frontend/.env.local
```

The only value missing from the templates that the backend needs is `SECRET_KEY`, which signs the session tokens. Generate a value with `openssl rand -hex 32`. All API keys are optional.

| Variable | Required for |
|---|---|
| `DATABASE_URL`, `REDIS_URL`, `CELERY_BROKER_URL`, `CELERY_RESULT_BACKEND` | Running the backend or a worker outside Docker. Docker Compose sets its own values |
| `ALPHA_VANTAGE_API_KEY`, `TWELVE_DATA_API_KEY` | Current prices and symbol search. Alpha Vantage is tried first |
| `FINNHUB_API_KEY` | Recent news for sentiment, the News Radar and the Opportunity Scout |
| `OPENAI_API_KEY` | Written explanations and analyses |
| `FRED_API_KEY` | Notebook 00 |
| `ALLOWED_ORIGINS` | Requests from an interface at another address |

## Obtaining the keys

| Service | Registration | Free tier |
|---|---|---|
| Alpha Vantage | https://www.alphavantage.co/support/#api-key | 25 requests per day |
| Twelve Data | https://twelvedata.com/register | Available |
| Finnhub | https://finnhub.io/register | 60 requests per minute |
| FRED | https://fred.stlouisfed.org/docs/api/api_key.html | 120 requests per minute |
| OpenAI | https://platform.openai.com/api-keys | Paid by use |

### Alpha Vantage

The key is issued after entering an email address; no account is needed.

![Alpha Vantage form to claim an API key](assets/alpha-vantage-claim-api-key.png)

### Twelve Data

After registering, open **API Keys** in the left panel.

![Twelve Data page with the API keys](assets/twelve-data-api-keys.png)

### Finnhub

After registering, the key is on the dashboard.

![Finnhub dashboard with the API key](assets/finnhub-dashboard.png)

### FRED

An account is required. Select **Request or view your API keys**, or open https://fredaccount.stlouisfed.org/apikeys.

![FRED page with the API keys](assets/fred-api-keys.png)

### OpenAI

Create a secret key at https://platform.openai.com/api-keys.

## Checking the keys

`backend/scripts/check_integrations.py` sends real requests to Alpha Vantage and OpenAI with the configured keys and prints the result. It uses quota, so it is not part of the test suite. Run it from `backend/`:

```bash
python -m scripts.check_integrations
```

## Optimiser tuning

The search used by the application is smaller than the one in notebook 03, so that a request takes seconds. These variables change it. They are read from the process environment: export them in the shell, or add them to `config/.env` when using Docker Compose.

| Variable | Application | Notebook 03 |
|---|---:|---:|
| `OPTIMIZATION_GENERATIONS` | 120 | 300 |
| `OPTIMIZATION_POPULATION` | 120 | 200 |
| `OPTIMIZATION_PATIENCE` | 25 | 50 |
| `OPTIMIZATION_RANDOM_SEED` | 42 | 30 seeds |
