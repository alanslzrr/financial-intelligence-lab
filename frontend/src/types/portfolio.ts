export interface PortfolioCreate {
  name: string
  description?: string
  base_currency: string
}

export interface PortfolioUpdate {
  name?: string
  description?: string
}

export interface PortfolioAsset {
  id: string
  asset_symbol: string
  quantity: string
  average_price: string
  current_price: string
  position_value: string
  gain_loss: string
  gain_loss_percent: string
  updated_at: string
}

export interface PortfolioResponse {
  id: string
  user_id: string
  name: string
  description: string | null
  base_currency: string
  total_value: string
  total_cost: string
  total_gain_loss: string
  total_gain_loss_percent: string
  created_at: string
  updated_at: string
}

export interface PortfolioDetailResponse extends PortfolioResponse {
  assets: PortfolioAsset[]
}
