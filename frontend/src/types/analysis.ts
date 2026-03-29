export interface TechnicalIndicators {
  rsi: number | null
  macd: { macd: number; signal: number; histogram: number } | null
  moving_averages: Record<string, number>
  volatility: number | null
  bollinger_bands: { upper: number; middle: number; lower: number } | null
  trend: string
  current_price: number | null
  price_change_30d: number | null
}

export interface AnalysisResponse {
  id: string
  analysis_type: "ASSET" | "PORTFOLIO"
  portfolio_id: string | null
  asset_symbol: string | null
  analysis_text: string
  technical_indicators: TechnicalIndicators | Record<string, unknown>
  generated_at: string
  expires_at: string
}
