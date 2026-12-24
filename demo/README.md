# Demonstration

Captures of the application, taken on 22 April 2026 with live news and, where available, live prices. They are grouped by page. Portfolio descriptions were typed in Spanish.

The figures shown by the application describe one moment and are not experimental results. Those are in the [main README](../README.md#results).

## Portfolios

![Three portfolio cards with value, cost, gain and return](assets/portfolio-1-list.png)

The list shows the value, cost, gain and return of each portfolio. The three examples test different conditions: four large technology and communication companies, a portfolio spread over several sectors, and a set of volatile stocks with a shorter price history.

![Portfolio detail with allocation, positions, news summary and top alerts](assets/portfolio-2-detail-news-radar.png)

The detail page combines the positions with the News Radar. The radar retrieves recent news for the holdings and for other companies of the same sectors, classifies it with FinBERT and orders it by portfolio exposure. The summary gives news coverage (four of four positions), weighted sentiment (0.069) and the most affected sector.

![News about the holdings and news about their sectors](assets/portfolio-3-direct-and-sector-news.png)

News about a holding is marked *Direct* and news about a peer is marked *Sector*. Each card shows the exposure of the portfolio and a relevance score.

## Sentiment

![Sentiment of AAPL, -0.04 and neutral, from ten news articles](assets/sentiment-analysis-1-aapl.png)

The page scores recent Finnhub news with FinBERT and shows the mean and the label of each article. If live news is not available, the service uses the headlines stored for 2020 to 2023 and states the source.

## Price prediction

![Five-day forecast for PEP with an error band, MAE and RMSE](assets/price-prediction-1-pep.png)

The forecast comes from the LSTM trained for the stock, with a maximum horizon of five days. MAE (0.0284) and RMSE (0.0408) are the errors of the 5-day return for PEP in the out-of-sample test. Over the whole universe this model does not improve on a forecast of zero; see [return prediction](../README.md#return-prediction).

## Optimisation

The three captures use the same five volatile stocks (MSTR, TSLA, NIO, CVNA and SMCI) and a risk-free rate of 2%. *Constraints certified* means that CP-SAT returned a portfolio that meets every limit.

| Objective | Expected return | Expected volatility | Sharpe ratio |
|---|---:|---:|---:|
| Sharpe | 38.08% | 46.53% | 0.775 |
| Minimum variance | 39.09% | 44.99% | 0.824 |
| Maximum return | 38.08% | 46.53% | 0.775 |

The metrics use historical mean returns, while the search also uses the signals. For this reason the Sharpe objective can show a lower ratio than minimum variance. Five assets, a limit of 25% per asset and a turnover cap leave a narrow feasible range, and in this run the Sharpe and maximum return objectives reached the same portfolio.

![Optimisation with the Sharpe objective](assets/optimization-1-max-sharpe.png)

![Optimisation with the minimum variance objective](assets/optimization-2-min-variance.png)

![Optimisation with the maximum return objective](assets/optimization-3-max-return.png)

## Rebalancing

![Overview of an explained plan with the recommended action Review](assets/rebalancing-1-overview.png)

The explained plan runs the optimiser and then a bias check, a timing decision per stock, a counter-argument and a final report. This plan has 11 actions and asks for a review. The turnover warning, 0.300144 against a limit of 0.300000, was a rounding error of the optimiser that was corrected after the capture.

![Final report of the plan](assets/rebalancing-2-final-report.png)

The final report summarises the weights, the signals used and the risks.

![Table with decision, confidence, drivers and justification for eleven stocks](assets/rebalancing-3-timing-table.png)

The timing table gives a decision, a confidence level and the drivers for each stock. This decision is an opinion on the moment to trade. It does not change the weights of the optimiser, and both can differ.

| Case | Optimiser | Timing decision | Bias check |
|---|---|---|---|
| AAPL | 9.07% to 0.00%, sell | Sell, medium confidence | No flag |
| XOM | 8.20%, hold | Buy, high confidence | No flag |
| MSFT | 9.69%, hold | Hold, medium confidence | Downside risk |

The detail of each stock lists the *allowed set*: the decisions that the rules leave open to the language model.

![Detail of AAPL with a sell decision](assets/rebalancing-4-aapl-sell.png)

![Detail of XOM with a hold action and a buy timing decision](assets/rebalancing-5-xom-buy-timing.png)

![Detail of MSFT with a downside risk flag](assets/rebalancing-6-msft-hold-bias-flag.png)

## Opportunity Scout

![Setup with universe, risk profile and signals](assets/opportunity-scout-1-setup.png)

The user selects the universe, the risk profile and the signals. The run scores every stock with fixed rules and keeps a shortlist.

![Ranked shortlist with PEP, ADBE and NTES](assets/opportunity-scout-2-results.png)

In this run PEP is a buy candidate, and ADBE and NTES are on watch. ADBE and NTES have higher scores than PEP, but a negative forecast or a severe drawdown turns a buy candidate into a watch item. Data freshness shows the oldest price date in the universe, 27 March 2025, because some stocks were read from the stored files.

![Score breakdown and market snapshot of PEP](assets/opportunity-scout-3-pep-breakdown.png)

The breakdown shows the six components of the score, the data used and the reasoning written by the language model.

![News and scoped questions about PEP](assets/opportunity-scout-4-pep-questions.png)

Questions are answered only with the snapshot, scores and headlines stored with the run.
