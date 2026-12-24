# Config

Backend environment variables live in `config/.env`. this file is git-ignored because it contains api keys and secrets. The frontend keeps browser-facing variables in `frontend/.env.local`.

## How to set it up

Copy the templates and fill in your values:

```bash
cp config/.env.example config/.env
cp frontend/.env.example frontend/.env.local
```

The only mandatory value is `SECRET_KEY` (generate one with `openssl rand -hex 32`). 

## Where to get the api keys

| api | sign-up | free tier |
|-----|---------|-----------|
| alpha vantage | https://www.alphavantage.co/support/#api-key | 25 calls/day |
| twelve data | https://twelvedata.com/register | free tier available |
| finnhub | https://finnhub.io/register | 60 calls/min |
| fred (notebook only) | https://fred.stlouisfed.org/docs/api/api_key.html | 120 calls/min |
| openai | https://platform.openai.com/api-keys | pay as you go |

### Twelve data

Register at https://twelvedata.com/register. Any email works, no Google auth required. After logging in, select **API Keys** in the left panel and copy your key.

![twelve data api key panel](assets/twelve-data-api-keys.png)

### Finnhub

Same flow at https://finnhub.io/login. Any email works — log in and the key is on the dashboard.

![finnhub dashboard](assets/finnhub-dashboard.png)

### Alpha vantage

Same idea — you can claim a key with just an email, no user/password required.

![alpha vantage claim api key](assets/alpha-vantage-claim-api-key.png)

### FRED

FRED needs a real account (user/password). Once you're in, select **Request or view your API keys** — it will ask you to authenticate again and open https://fredaccount.stlouisfed.org/apikeys, where the key is ready to copy.

![fred panel](assets/fred-api-keys.png)

### OpenAI 

You can find your Secret API key on the API key page. https://platform.openai.com/api-keys

## Checking the keys

`backend/scripts/check_integrations.py` sends real requests to Alpha Vantage and OpenAI with the configured keys and prints the result. It uses quota, so it is not part of the test suite. Run it from `backend/`:

```bash
python -m scripts.check_integrations
```
