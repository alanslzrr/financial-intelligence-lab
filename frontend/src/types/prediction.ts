export interface PredictionRequest {
  symbol: string
  horizon_days: number
  model_type: "lstm"
}

export interface PriceForecast {
  date: string
  predicted_price: number
  confidence_lower: number | null
  confidence_upper: number | null
}

export interface PredictionResponse {
  symbol: string
  model_type: string
  horizon_days: number
  current_price: number | null
  forecasts: PriceForecast[]
  mae: number | null
  rmse: number | null
  source: string | null
}
