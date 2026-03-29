export interface OptimizationRequest {
  portfolio_id: string
  algorithm: "genetic" | "pso"
  generations: number
  risk_free_rate: number
  objective: "sharpe" | "min_variance" | "max_return"
}

export interface AssetWeight {
  symbol: string
  weight: number
}

export interface OptimizationResponse {
  portfolio_id: string
  algorithm: string
  weights: AssetWeight[]
  expected_annual_return: number
  expected_annual_volatility: number
  sharpe_ratio: number
}
