# api documentation

here we keep usage notes, rate limits, and examples for each external api we use.

---

## alpha vantage

- docs: https://www.alphavantage.co/documentation/
- key env var: `ALPHA_VANTAGE_API_KEY`
- free tier: 25 requests/day, 5 requests/min
- endpoints we use:
  - `TIME_SERIES_DAILY` -- daily historical prices
  - `SYMBOL_SEARCH` -- symbol search
  - `NEWS_SENTIMENT` -- news with sentiment scores

---

## finnhub

- docs: https://finnhub.io/docs/api
- key env var: `FINNHUB_API_KEY`
- free tier: 60 requests/min
- endpoints we use:
  - `GET /news` -- market news by category
  - `GET /company-news` -- news for a specific company
  - `GET /quote` -- current price

---

(we add more apis here as we go.)
