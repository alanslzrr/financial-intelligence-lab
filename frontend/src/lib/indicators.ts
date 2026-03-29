// technical indicator calculations for the chart panels
// we compute these on the frontend from the ohlc data we already have

export interface IndicatorData {
  date: string
  rsi: number | null
  macd: number | null
  signal: number | null
  histogram: number | null
}

function ema(values: number[], period: number): number[] {
  const k = 2 / (period + 1)
  const result: number[] = []

  // start with sma for the first value
  let sum = 0
  for (let i = 0; i < Math.min(period, values.length); i++) {
    sum += values[i]
  }
  result.push(sum / Math.min(period, values.length))

  // then apply ema formula
  for (let i = 1; i < values.length; i++) {
    if (i < period) {
      // still warming up, use sma
      const slice = values.slice(0, i + 1)
      result.push(slice.reduce((a, b) => a + b, 0) / slice.length)
    } else {
      result.push(values[i] * k + result[i - 1] * (1 - k))
    }
  }

  return result
}

export function calculateRSI(closes: number[], period: number = 14): (number | null)[] {
  const rsi: (number | null)[] = []

  if (closes.length < period + 1) {
    return closes.map(() => null)
  }

  // calculate price changes
  const changes: number[] = []
  for (let i = 1; i < closes.length; i++) {
    changes.push(closes[i] - closes[i - 1])
  }

  // first rsi uses sma of gains and losses
  let avgGain = 0
  let avgLoss = 0
  for (let i = 0; i < period; i++) {
    if (changes[i] > 0) avgGain += changes[i]
    else avgLoss += Math.abs(changes[i])
  }
  avgGain /= period
  avgLoss /= period

  // first data point has no rsi
  rsi.push(null)

  // warming up period
  for (let i = 0; i < period; i++) {
    rsi.push(null)
  }

  // first real rsi value
  const rs = avgLoss === 0 ? 100 : avgGain / avgLoss
  rsi[period] = 100 - 100 / (1 + rs)

  // remaining values use smoothed averages
  for (let i = period; i < changes.length; i++) {
    const gain = changes[i] > 0 ? changes[i] : 0
    const loss = changes[i] < 0 ? Math.abs(changes[i]) : 0

    avgGain = (avgGain * (period - 1) + gain) / period
    avgLoss = (avgLoss * (period - 1) + loss) / period

    const currentRs = avgLoss === 0 ? 100 : avgGain / avgLoss
    rsi.push(100 - 100 / (1 + currentRs))
  }

  return rsi
}

export function calculateMACD(
  closes: number[],
  fastPeriod: number = 12,
  slowPeriod: number = 26,
  signalPeriod: number = 9
): { macd: (number | null)[]; signal: (number | null)[]; histogram: (number | null)[] } {
  if (closes.length < slowPeriod) {
    const nulls = closes.map(() => null)
    return { macd: nulls, signal: nulls, histogram: nulls }
  }

  const emaFast = ema(closes, fastPeriod)
  const emaSlow = ema(closes, slowPeriod)

  // macd line = fast ema - slow ema
  const macdLine: (number | null)[] = []
  const macdValues: number[] = []

  for (let i = 0; i < closes.length; i++) {
    if (i < slowPeriod - 1) {
      macdLine.push(null)
    } else {
      const val = emaFast[i] - emaSlow[i]
      macdLine.push(val)
      macdValues.push(val)
    }
  }

  // signal line = ema of macd values
  const signalEma = ema(macdValues, signalPeriod)
  const signalLine: (number | null)[] = []
  const histogramLine: (number | null)[] = []

  let signalIdx = 0
  for (let i = 0; i < closes.length; i++) {
    if (macdLine[i] === null) {
      signalLine.push(null)
      histogramLine.push(null)
    } else {
      if (signalIdx < signalPeriod - 1) {
        signalLine.push(null)
        histogramLine.push(null)
      } else {
        const sig = signalEma[signalIdx]
        signalLine.push(sig)
        histogramLine.push((macdLine[i] as number) - sig)
      }
      signalIdx++
    }
  }

  return { macd: macdLine, signal: signalLine, histogram: histogramLine }
}

export function computeIndicators(
  prices: Array<{ date: string; close: number }>
): IndicatorData[] {
  const closes = prices.map((p) => p.close)
  const rsiValues = calculateRSI(closes)
  const { macd, signal, histogram } = calculateMACD(closes)

  return prices.map((p, i) => ({
    date: p.date,
    rsi: rsiValues[i] ?? null,
    macd: macd[i] ?? null,
    signal: signal[i] ?? null,
    histogram: histogram[i] ?? null,
  }))
}
