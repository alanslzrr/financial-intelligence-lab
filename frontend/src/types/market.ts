export interface AssetSearchResult {
  symbol: string
  name: string
  asset_type: string
  currency: string
}

export interface AssetInfo {
  symbol: string
  name: string
  asset_type: string
  currency: string
  exchange: string | null
  description: string | null
}

export interface CurrentPriceResponse {
  symbol: string
  price: string
  timestamp: string
  currency: string
}

export interface PricePoint {
  timestamp: string
  open_price: string
  high_price: string
  low_price: string
  close_price: string
  volume: string
}

export interface HistoricalPriceResponse {
  symbol: string
  currency: string
  prices: PricePoint[]
}
