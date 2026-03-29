# resources index

this is where we keep track of all the external resources we use in the project.
we don't store any actual data here -- just notes on how to get it.

---

## datasets

| name | source | what we use it for | license |
|------|--------|--------------------|---------|
| (we fill this in as we go) | | | |

---

## apis

| api | base url | endpoints we use | free tier | key required |
|-----|----------|------------------|-----------|--------------|
| Alpha Vantage | alphavantage.co | TIME_SERIES_DAILY, SYMBOL_SEARCH, NEWS_SENTIMENT | 25 req/day | yes (`ALPHA_VANTAGE_API_KEY`) |
| Finnhub | finnhub.io | /news, /quote | 60 req/min | yes (`FINNHUB_API_KEY`) |

---

## pre-trained models

| model | source | what we use it for | approx. size |
|-------|--------|--------------------|--------------|
| ProsusAI/finbert | HuggingFace | financial sentiment analysis | ~440 MB |
| (we fill this in as we go) | | | |
