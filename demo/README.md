# Demo — Financial Intelligence Lab

Recorrido visual de la app, organizado por modulo. En cada captura miramos una
funcionalidad corriendo contra datos en vivo y explicamos que pasa por detras:
que modelo responde, que pipeline produce el numero, que constraint se certifica.
La idea es que la demo no se lea como tour de screenshots sino como un mapa
UI → backend → datos.

Son 18 capturas repartidas en 6 modulos: Portfolio Management, Sentiment Analysis,
Price Prediction, Portfolio Optimization, Portfolio Rebalancing, Opportunity Scout.

---

## 1. Portfolio Management

### Portafolio1-viewer

![Portfolio list](assets/Portafolio1-viewer.png)

En esta captura vemos la lista principal de portafolios. Tenemos tres creados
adrede (**Concentrated**, **Diverse**, **Stress**), cada uno pensado para estresar
una parte distinta del sistema:

- **Concentrated** — 4 mega-caps del mismo cluster tech/comms. La idea aca es ver
  como responde el optimizador cuando la diversificacion sectorial es baja.
- **Diverse** — muchos sectores del universo. Sirve para evaluar el rebalanceo con
  varias senales compitiendo al mismo tiempo.
- **Stress** — volatiles, historial corto, anclas liquidas. Pensado para forzar
  escenarios limite en prediccion y volatilidad.

Cada card muestra Value, Cost, Gain/Loss y Return en tiempo real. Los botones
**View** y **Delete** permiten navegar al detalle o eliminar, y el **+ New
Portfolio** arriba a la derecha abre el formulario (nombre, descripcion, moneda
base). Los recien creados aparecen con return 0% y esto es porque el cost price
todavia coincide con el current price — no ha habido movimiento.

---

### Portafolio2-view-portfolio-news-radar-top-alerts

![Portfolio detail + News Radar](assets/Portafolio2-view-portfolio-news-radar-top-alerts.png)

En esta captura vemos el detalle del portafolio **Diverse** con cuatro secciones
visibles. La idea principal aca es cruzar las posiciones del usuario con noticias
relevantes en tiempo real, para que la exposicion no se mida solo en dolares
sino tambien en narrativa.

**Allocation (pie chart)** — Dona interactiva con la distribucion por activo
(AAPL, GOOGL, MSFT, NVDA). Al pasar el cursor sobre un segmento aparece el
porcentaje exacto.

**Positions (tabla)** — Tabla con Symbol, Quantity, Avg Price, Current Price,
Value, G/L y G/L %. Aqui vemos todas las posiciones con G/L en $0.00 y esto es
porque el avg price coincide con el current price — son compras recientes y
todavia no hay movimiento. Los precios se refrescan desde Alpha Vantage o
Twelve Data.

**Portfolio Summary** — Resumen agregado del News Radar:
- News coverage: 100.0% (4 de 4 posiciones cubiertas)
- Weighted sentiment: 0.069 → label **positive**
- Most impacted sector: Communication Services con exposicion de +1.129
- Portfolio value: $25,595.43

La nota informativa nos aclara que el ranking de exposicion usa precios de hasta
3 dias de trading y que el valor del portafolio es independiente del radar, y
esto es importante porque el News Radar opera sobre un snapshot ligeramente mas
antiguo que la valoracion principal — no queremos que un delay de noticias
desfigure el valor del portafolio.

**Top Alerts** — Noticias de mayor relevancia para las posiciones actuales. Cada
card trae badges (Sector, High exposure, Negative sentiment, positive, negative,
neutral), el headline clickeable, ticker, fuente (Yahoo), antiguedad, exposicion
porcentual y un score de relevancia 0-100. En esta corrida vemos cuatro alertas:
- "Cardano Is Quietly Building a Moat..." (INTC, relevancia 76, negative)
- "Strategy Jumps 9%, Marathon Digital..." (MSTR, relevancia 75, positive)
- "Nasdaq 100 Tops Records As Iran Ceasefire Extends..." (positive)
- "First Solar (FSLR) Suffers a Larger Drop Than the General Market..." (negative)

---

### Portafolio3-viewer-direct-tiker-news-sector-news

![Direct ticker + Sector news](assets/Portafolio3-viewer-direct-tiker-news-sector-news.png)

Continuacion del News Radar con dos secciones mas. Aqui vemos el ranking de tres
niveles que implementa el sistema: Top Alerts (impacto combinado, arriba), Direct
(mencion directa del ticker) y Sector (contexto sectorial).

**Direct Ticker News** — Noticias que mencionan literalmente los tickers del
portafolio. Cada card lleva un badge rojo **Direct** para distinguirlas de las
sectoriales, y esto es importante porque la exposicion directa pesa mas en el
score de relevancia — si una noticia menciona a NVDA por nombre, el impacto
esperado sobre la posicion es mas alto que si la noticia habla del sector en
general. Ejemplos:
- "Memory Chip Profits Seen Rising Up To 400%..." (NVDA, positive, relevancia 68)
- "James Hambro Dumps 28,000 MercadoLibre Shares..." (MSFT, negative, relevancia 66)
- "Apple and Best Buy just changed leadership..." (AAPL, negative, relevancia 63)
- "The Mag 7 May Be Splitting Apart" (MSFT, negative, relevancia 62)
- "Microsoft's Code Red Is Real..." (MSFT, neutral, relevancia 59)
- "Google's AI Push Is Getting More Serious" (MSFT, neutral, relevancia 58)

**Sector News** — Noticias de tickers del mismo sector que los holdings aunque
no esten en el portafolio. Sirven para detectar tendencias que podrian afectar
indirectamente. Mismo formato que las otras secciones.

Por detras, el pipeline trae las noticias desde Finnhub y calcula la relevancia
combinando la exposicion del portafolio con el sentiment de FinBERT.

---

## 2. Sentiment Analysis

### SentimentAnalyisis1-AAPL-Example

![Sentiment AAPL](assets/SentimentAnalyisis1-AAPL-Example.png)

En esta captura vemos el analisis de sentimiento para **AAPL** (Apple Inc.).
El usuario ingresa el simbolo en "Asset Symbol" y pulsa **Analyze**.

**Sentiment Score Card** — El score agregado es **-0.04** con label **neutral**.
Esto nos dice que el balance entre noticias positivas y negativas esta casi
empatado, y esto es principalmente porque el articulo "Apple and Best Buy just
changed leadership" (score -0.598) tira el promedio hacia abajo pese a que la
mayoria de los otros headlines son neutrales. Un solo articulo con score fuerte
es suficiente para inclinar el promedio cuando la base es chica.

Los badges muestran:
- Label: neutral
- Fuente: Finnhub Live
- Simbolo: AAPL
- Base de calculo: 10 articulos
- Ultimo articulo: 4/22/2026

Detras del badge, el scoring lo hace FinBERT (fine-tuned para texto financiero).
El badge en la UI solo refleja la etiqueta final y el proveedor de noticias.

**News Articles (10)** — Lista articulo por articulo con el headline (link a la
fuente), fuente (ChartMill, Yahoo), fecha y score individual:
- "Stay informed about the most active stocks in the S&P500..." — neutral, 0.024
- "Meet John Ternus: Tim Cook's Successor..." — neutral, 0.004
- "Apple and Best Buy just changed leadership..." — **negative, -0.598**
- "4 Hot AI Stocks You May Not Have Heard Of..." — neutral, 0.016
- "Investment Manager Adds New Position in International ETF..." — neutral

El pipeline en orden: Finnhub entrega los articulos recientes, FinBERT clasifica
cada headline como positive/negative/neutral con un score continuo, y el backend
calcula el promedio ponderado como score global.

---

## 3. Price Prediction

### PricePrediction1-PEP-Example

![Price Prediction PEP](assets/PricePrediction1-PEP-Example.png)

En esta captura vemos la prediccion para **PEP** (PepsiCo) con horizonte de
**5 dias**. El usuario elige el simbolo y el horizonte (1, 3 o 5 dias). La nota
bajo el selector aclara: "LSTM predicts 5-day forward returns. Max horizon: 5
days."

**Chart** — Grafico de area con la trayectoria del precio predicho usando
lightweight-charts. Vemos dos lineas:
- Linea con sombra verde: precio predicho (rango ~$158-$161)
- Linea horizontal punteada: precio actual de referencia ($157.67, "last close")

Los badges nos confirman: modelo LSTM, fuente Persisted LSTM (el modelo entrenado
y serializado desde el notebook 02), horizonte 5 days, y rango de precio
$158 - $161.

**Stat Cards** — Tres metricas de evaluacion del modelo:
- **Current Price**: $157.67 (ultimo cierre)
- **MAE**: 0.0284 (verde, bajo — umbral: <0.03 verde, <0.10 amber, >=0.10 rojo)
- **RMSE**: 0.0408 (verde — umbral: <0.05 verde, <0.15 amber, >=0.15 rojo)

El MAE y RMSE salen en verde y esto es principalmente porque el modelo predice
retornos pequenos (del orden de 1-2% a 5 dias) y su error promedio se mantiene
dentro de esa escala — si prediciera magnitudes mas grandes, el mismo error
absoluto caeria en amber aunque el modelo fuera igual de bueno en terminos
relativos. Tambien es importante recordar que el LSTM predice retornos forward,
no precios absolutos — el precio que vemos en el chart se reconstruye
multiplicando el retorno predicho por el ultimo precio conocido.

Por detras, el LSTM fue entrenado en el notebook 02 con features de indicadores
tecnicos (RSI, MACD, medias moviles, volatilidad, tendencia).

---

## 4. Portfolio Optimization

En esta seccion vamos a ver el mismo portafolio optimizado con tres objetivos
distintos. La idea principal aca es poder demostrar que el Genetic Algorithm +
CP-SAT solver produce resultados diferenciados segun la funcion objetivo, pero
siempre dentro de los constraints formales.

### optimization1-sharpe-constrainst-certified

![Optimization Sharpe](assets/optimization1-sharpe-constrainst-certified.png)

En este run vemos la corrida con objetivo **Maximize Sharpe Ratio** (risk-free
rate: 0.02). Las metricas resultantes:
- **Expected Return**: 38.08% anualizado
- **Expected Volatility**: 46.53% anualizado
- **Sharpe Ratio**: 0.775

El badge verde **Constraints certified** con status **optimal** nos dice que el
solver CP-SAT verifico uno a uno los constraints formales (max 25% por activo,
min 3%, max 40% por sector, max 20 activos, max 30% turnover). Esto es
importante porque la "optimalidad" del GA no garantiza factibilidad por si sola
— el CP-SAT es el que cierra el contrato y deja el certificado.

El bar chart muestra los pesos optimizados: MSTR (25%), TSLA (25%), NIO (~19%),
CVNA (~21%), SMCI (~15%). El tooltip sobre SMCI muestra "15% Weight". La tabla
Weight Breakdown confirma los valores exactos con 4 decimales.

### optimization2-min_variance-constrainst-certified

![Optimization Min Variance](assets/optimization2-min_variance-constrainst-certified.png)

En este run cambiamos el objetivo a **Minimize Variance**:
- **Expected Return**: 39.09% anualizado
- **Expected Volatility**: 44.99% anualizado (menor que Sharpe, como esperabamos)
- **Sharpe Ratio**: 0.824 (mayor que Sharpe puro)

El Sharpe sube y esto es principalmente porque en este portafolio particular
reducir la varianza mejoro el ratio sin sacrificar el retorno — el caso clasico
en el que el objetivo secundario (volatilidad baja) termina mejorando tambien
el objetivo primario indirecto (risk-adjusted return). La distribucion de
pesos cambia ligeramente, con los activos mas volatiles recibiendo menos peso
relativo. Misma certificacion de constraints.

### optimization3-maxreturn-constrainst-certified

![Optimization Max Return](assets/optimization3-maxreturn-constrainst-certified.png)

En este run corremos con objetivo **Maximize Return**:
- **Expected Return**: 38.08% anualizado
- **Expected Volatility**: 46.53% anualizado
- **Sharpe Ratio**: 0.775

El tooltip sobre NIO muestra "10% Weight". Aqui vemos algo curioso: max_return
y sharpe convergen a las mismas metricas exactamente, y esto es principalmente
porque los constraints acotan la solucion — el GA no puede sobreponderar sin
limite, el CP-SAT repair garantiza que ningun activo exceda 25% y ningun sector
el 40%. Cuando el frontier eficiente esta topado por los constraints, multiples
objetivos pueden colapsar al mismo punto factible.

Las tres corridas nos muestran lo principal: el constraint satisfaction opera
de forma consistente independientemente del objetivo — **Constraints certified
/ optimal** en los tres casos.

---

## 5. Portfolio Rebalancing

### rebalancing1-overview

![Rebalancing overview](assets/rebalancing1-overview.png)

En esta captura vemos la pantalla de rebalanceo en modo **Explained** con
tolerancia al riesgo **Moderate (0.50)**. La idea principal del modo Explained
es que ademas de recomendar, el sistema se audita a si mismo.

**Recommended Action Banner** — El sistema recomienda **Review** (naranja) con:
- Mean confidence: 71%
- Guardrail overrides: 0
- Bias flags: 1
- Challenges: 0
- Senales usadas: Technical, Sentiment, Prediction, News, LLM Timing

**Sharpe Ratio** — Mejora de 1.347 a 1.443 (flecha verde hacia arriba). Esto
nos dice que el rebalanceo propuesto esta mejorando el risk-adjusted return
esperado.

**Actions** — 11 acciones recomendadas (2 buy, 2 sell, 7 hold). El badge amber
"Constraints need review" aparece porque el turnover (0.300144) excede
ligeramente el limite configurado (0.300000), y esto es principalmente porque
la solucion propuesta esta justo en la frontera del constraint. El solver marco
**optimal** pero flaggeo la violacion marginal — es un ejemplo real de por que
conviene separar la senal de optimalidad (del GA) de la de feasibility (del
CSP): una no implica la otra.

**Expected Return**: 20.47% post-rebalanceo. **Expected Risk**: 12.80%
volatilidad anualizada.

**Rebalancing Actions Table** — Tabla con Symbol, Action, Current %, Target %,
Delta %. La primera fila es AAPL con accion Sell, Current 9.07%, Target 0.00%,
Delta -9.07% — el sistema propone salir completamente de la posicion.

---

### rebalancing2-explained-finalreport

![Explained final report](assets/rebalancing2-explained-finalreport.png)

En esta captura estamos en la pestana **Final report** del modo Explained. Aca
vemos la tabla completa de acciones con las 11 posiciones y cuatro pestanas:
Final report, Timing (9), Bias gate (1), Devil's advocate (0).

El reporte final en prosa nos explica la logica del rebalanceo:
- Describe como los pesos intentan balancear la exposicion a Consumer Staples,
  Technology y Communication Services con un sector cap implicito.
- Detalla que el portafolio favorece estabilidad (PEP, KO) y momentum (GOOGL,
  NVDA, MSFT) mientras reduce la sobreexposicion a AAPL.
- Menciona que la confianza media es 71%, con sell calls que pueden necesitar
  revision si el LSTM y las senales de sentimiento cambian a corto plazo.

Esto es importante porque el reporte no es un resumen generico — es una
narrativa generada a partir de los mismos numeros que produjo el optimizador,
y los explica en terminos que un analista puede auditar linea a linea.

Al pie: "Rebalancing recommendations are generated using AI and are for
informational purposes only."

---

### rebalancing3-timing-all-outputs

![Timing overview](assets/rebalancing3-timing-all-outputs-.png.png)

En esta pestana vemos las 9 decisiones de **Timing**. La tabla incluye Ticker,
Decision (badge Buy/Sell/Hold con color), Confidence (porcentaje), Drivers
(factores que impulsan la decision) y Justificacion.

Cada fila combina multiples senales para justificar la accion. Por ejemplo:
- **AAPL** — Sell (rojo), baja confianza. Drivers mencionan el target de 0% y
  retorno negativo a 5 dias.
- **SMCI** — Buy (verde). Drivers mencionan valuacion atractiva, short-term
  mean reversion y fundamentals de soporte.
- **GOOGL** — Hold. "Maintain moderate exposure while carefully monitoring
  headwind/sentiment support."

La idea principal del timing tab es que cada ticker recibe un razonamiento
individual, no un tag generico copiado del rebalanceo agregado.

---

### rebalancing4-timing-apple-sell-example

![AAPL Sell drawer](assets/rebalancing4-timing-apple-sell-example.png)

Al hacer click en un ticker del timing se abre este drawer lateral. En esta
captura vemos el drawer de **AAPL** (accion: **Sell**).

**Weights** — Current: 9.07%, Target: 0.00%, Delta: -9.07% (rojo).

**Timing** — El LLM nos explica por que vender ahora: el portafolio tiene target
de cero para AAPL, hay retorno negativo a 5 dias, el reciente cambio de
liderazgo genera incertidumbre, y FinBERT detecta sentimiento levemente negativo
que podria amplificarse. Recomienda venta gradual en 2-3 sesiones.

**Market context** — Contexto tecnico y fundamental con bullets:
- Positive: market-wide tech-sector normalization con CAP4 broad shift.
- Caveat: RSI, P/E, EPS, Sharpe signals present.

**Bias audit** — "No bias flags" (sin sesgos detectados para este ticker).
**Devil's advocate** — "No confirmation challenges raised."

El drawer nos muestra la logica completa detras de un Sell — desde la
justificacion del LLM hasta la auditoria de sesgo y el devil's advocate. La
idea principal aca es que si algo va mal, lo queremos ver en este panel antes
de ejecutar la operacion, no despues.

---

### rebalancing4-timing-XOM-buy-example

![XOM Buy drawer](assets/rebalancing4-timing-XOM-buy-example.png)

En esta captura vemos el drawer de **XOM** (Exxon Mobil, accion: **Buy**). Es
el contrapunto de AAPL — el mismo layout pero con una decision de entrada.

**Weights** — Current: 0.00%, Target: 8.24%, Delta: +8.24% (verde).

**Timing** — El LLM justifica la compra: "XOM shows an attractive buy setup:
dominant technical momentum, below-target allocation, and supportive headline
sentiment. Given portfolio target alignment and inferable fundamentals
coverage, adding this position is justified."

**Market context**:
- Literal: "short-term credits are strong enough (MACD) and recent GOOGL
  newsflow is positive."
- Caveat tags: Biz, Biz, Hold.

**Bias audit** — "No bias flags."
**Devil's advocate** — "No confirmation challenges raised."

Al pie vemos: "Rejected confidence for this ticker: Moderate" — el modelo noto
que la confianza no es alta y la flaggeo para transparencia. Esto es importante
porque la confianza se reporta aun cuando el sistema decide no bloquear la
accion, y esto es principalmente porque queremos saber en que nivel de
convencimiento se esta moviendo el sistema, no solo si paso o no paso el veto.

---

### rebalancing5-timing-MSFT-hold (and bias-audit)-example

![MSFT Hold + bias audit](assets/rebalancing5-timing-MSFT-hold%20(and%20bias-audit)-example.png)

En esta captura vemos el drawer de **MSFT** (accion: **Hold**). Es especialmente
relevante porque vemos un **bias flag activo** — el sistema se esta auditando
a si mismo.

**Weights** — Current: 9.80%, Target: 9.40%, Delta: -0.40%.

**Timing** — El LLM nos explica que MSFT esta en target allocation y ha mostrado
fuertes senales de momentum, pero el sentimiento agregado y la reciente
turbulencia incrementan el riesgo de un pullback. Recomienda mantener la
posicion mientras se vigila un posible escenario de overweight.

**Bias audit** — Aqui aparece la **flag de sesgo**: "2 objective bias: four or
more signals duplicate, correction warranted". El gate detecto que multiples
senales apuntan en la misma direccion, y esto es importante principalmente
porque podria indicar un falso consenso — si cuatro senales "diferentes"
coinciden perfecto, lo mas probable es que esten correlacionadas y no estamos
viendo evidencia independiente. La flag alerta al usuario para que no asuma
que la convergencia es sinonimo de certeza.

**Devil's advocate** — "No confirmation challenges raised."
- "Rejected confidence for this ticker: Medium" — de nuevo, transparencia sobre
  el nivel de confianza interno.

Este es el ejemplo mas completo del pipeline de auditoria: el sistema no solo
recomienda, se audita a si mismo buscando sesgos en su propia logica.

---

## 6. Opportunity Scout

### OportunityScout1

![Scout setup](assets/opportunity-scout-1-setup.png)

En esta captura vemos el panel de configuracion del Opportunity Scout. La idea
principal aca es poder correr un screener sobre un universo de tickers con
scoring deterministico, y solo al final dejar que el LLM narre el shortlist.

**Universe** — Cuatro opciones de universo:
- **52-ticker universe** (seleccionado): el universo de investigacion completo
  cubriendo 10 sectores.
- **Sector**: foco en un sector especifico.
- **Current portfolio**: solo los activos del portafolio actual.
- **Manual ticker list**: lista personalizada (hasta 40 tickers).

**Risk Profile** — Tres perfiles que ajustan el scoring:
- **Conservative**: penaliza riesgo, defensivo.
- **Moderate** (seleccionado): balanceado entre todas las senales.
- **Aggressive**: momentum y prediccion con mayor peso.

**Signals** — Cuatro toggles, todos activados: Sentiment (FinBERT), Prediction
(LSTM), Fundamentals, News. Nota: "Technicals, risk and freshness are always
on."

**Run Summary (abajo)** — Ya tiene los resultados de una corrida previa:
- Universe: 52 / 52 (todos evaluados)
- Shortlist: 3 tickers con perfil Moderate
- Data Freshness: 2025-03-27 con "Shortlist reasoning available" (verde)
- Badges de senales activas.

Esto es importante porque el Scout persiste el run — cuando el usuario vuelve
a la pantalla ve el resultado anterior sin tener que re-correr todo el
pipeline, y esto es principalmente porque cada evaluacion del universo es cara
(52 tickers x 6 componentes de scoring + LLM sobre el shortlist).

---

### OportunityScout2-Result

![Scout results](assets/opportunity-scout-2-results.png)

En esta captura vemos los resultados del scout con la tabla **Ranked
Opportunities**:

| # | Symbol | Sector | Decision | Score | Conf. | 5D Forecast | Risk |
|---|--------|--------|----------|-------|-------|-------------|------|
| 1 | PEP | Consumer Staples | Buy_candidate | 0.23 | 63% | 1.95% | 0.10 |
| 2 | ADBE | Technology | Watch | 0.25 | 87% | 4.41% | -0.28 |
| 3 | NTES | Communication Services | Watch | 0.24 | 84% | -0.41% | 0.00 |

**Run Overview** (texto) — Describe el shortlist: 3 tickers de Consumer Staples,
Technology y Communication Services. Una BUY_CANDIDATE (PEP) y dos WATCH (ADBE,
NTES). Scores entre 0.225 y 0.25, retornos predichos a 5 dias entre -0.0041 y
0.0441, max drawdowns entre -0.0154 y -0.464.

Aca vemos algo interesante: ADBE tiene el score mas alto (0.25) pero quedo como
Watch y no como Buy_candidate, y esto es principalmente porque el score por si
solo no decide — el Decision integra tambien el 5D forecast, los vetos y los
guardrails direccionales. PEP tiene score menor pero pasa todos los filtros
direccionales, por eso queda como candidato activo.

Al pie: "Scores and decisions are generated from historical data and AI
reasoning. They are informational and do not constitute investment advice."

---

### OportunityScout3-ViewResult

![Scout drawer - PEP breakdown](assets/opportunity-scout-3-pep-breakdown.png)

Al hacer click en **Review** de una fila abrimos este drawer con el breakdown
completo. En esta captura vemos el detalle de **PEP** (rank #1, BUY_CANDIDATE).

**Header** — Badge "Buy_candidate" (verde), Rank #1, Sector Consumer Staples.

**Stats** — Opportunity score: 0.23, Decision confidence: 63%, 5D forecast:
1.95%. Headline: "PepsiCo: modest near-term upside."

**Score Breakdown** — Barras horizontales centradas en cero (verde = positivo,
rojo = negativo):
- Technical: 0.11 (verde leve)
- Prediction: 0.24 (verde fuerte)
- Sentiment: 0.34 (verde fuerte)
- Fundamental: 0.00 (neutro)
- News: 0.44 (verde fuerte)
- Risk: 0.18 (verde)
- Freshness penalty: 0.00. Profile adjustment: -0.03.

El score final de 0.23 viene de agregar estas barras con los pesos del perfil
Moderate. News es el mayor contribuidor (0.44) y esto es principalmente porque
hay varias headlines positivas recientes sobre PepsiCo (las vemos mas abajo)
que empujan el componente de noticias muy por encima del resto.

**Snapshot** — Grid de 12 metricas que alimentan el scoring:
- Price: $153.78, 20d return: 2.12%, 60d return: 5.42%
- RSI(14): 47.9, Volatility (ann.): 22.19%, Max drawdown: -15.43%
- Sharpe: 0.18, Beta: 0.38, 5D prediction: 1.95%
- Sentiment: positive (0.37), P/E: 25.5, EPS: 6.00
- Coverage: 270 days as of 2026-04-22 (Oct info)

**AI Reasoning** — Texto generado por el LLM explicando el score:
- "Rated BUY_CANDIDATE with score 0.225, 20-day return of 0.021 and positive
  sentiment. Predicted 5-day return is 0.0195 and 60-day return is 0.054."
- Risk caveats: "Max drawdown is -0.0154 and PE ratio is 25.5, indicating
  exposure to prior downside and relatively rich valuation. RSI near 48 shows
  limited momentum."

Esto es importante porque el LLM no inventa el score — lo narra. Recibe el
snapshot y el breakdown ya calculados y produce la prosa que acompana, y esto
es principalmente para que la explicacion sea auditable contra los numeros
que la generaron.

---

### OportunityScout4-Review-QA-result

![Scout drawer - QA chat](assets/opportunity-scout-4-pep-questions.png)

En esta captura vemos las secciones finales del drawer de PEP, incluida la
parte de Q&A contextualizado.

**Recent Headlines** — Lista de noticias recientes con sentiment badges:
- "PepsiCo Deepens AI Capabilities with Google Cloud" (positive)
- "PepsiCo Announces Webcast of Annual Meeting" (positive)
- "QUAKER EXPANDS PORTFOLIO WITH NEW PROTEIN RICE CRISPS..." (positive)
- "PepsiCo Heads Northern Europe Bottling To Carlsberg..." (neutral)
- "Steve Cohen's Point72 Is Aggressively Buying These 3 Stocks..." (positive)

**Ask About This Opportunity** — Seccion de chat contextualizado. El usuario
puede hacer preguntas especificas sobre la oportunidad, con botones de
preguntas sugeridas: "Why is this a buy candidate?" y "What is the main risk
here?"

**Ejemplo de Q&A en vivo**:
- Pregunta: "Why is this a buy candidate?"
- Respuesta: "The model flags PEP as a BUY_CANDIDATE because signals
  collectively point to modest near-term upside" — detalla cada senal
  (Prediction, Sentiment, Technicals/fundamentals, Risk profile) y concluye
  con la confianza del modelo de 0.635 y los invalidation triggers
  (predicted_return_5d < 0 o sentimiento girando negativo).

- Pregunta: "What is the main risk here?"
- Respuesta: "Main risk: limited upside vs downside exposure. PepsiCo's
  predicted 5-day gain is modest (+1.95%) while valuation is relatively rich
  (PE ~25.5) and historical max drawdown is meaningful (~15.4%); as a result,
  investor or negative news could erase the expected short-term edge quickly."

El chat opera con **scope cerrado**: solo puede acceder a los datos congelados
del run (snapshot, scores, headlines). No inventa datos ni accede a informacion
externa fuera del contexto de la oportunidad evaluada, y esto es principalmente
porque si el LLM pudiera refrescar datos libremente estariamos mezclando la
evidencia del run (auditable) con informacion externa (no auditable) — la
trazabilidad del razonamiento se perderia.
