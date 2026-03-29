export interface OperationCreate {
  portfolio_id: string
  asset_symbol: string
  operation_type: "BUY" | "SELL"
  quantity: string
  price: string
  fees: string
  operation_date: string
  notes?: string | null
}

export interface OperationUpdate {
  operation_date?: string
  notes?: string | null
}

export interface OperationResponse {
  id: string
  portfolio_id: string
  asset_symbol: string
  operation_type: "BUY" | "SELL"
  quantity: string
  price: string
  fees: string
  total_amount: string
  operation_date: string
  notes: string | null
  created_at: string
  updated_at: string
}

export interface OperationFilter {
  portfolio_id: string
  asset_symbol?: string
  operation_type?: "BUY" | "SELL"
  date_from?: string
  date_to?: string
  skip?: number
  limit?: number
}

export interface OperationStats {
  total_operations: number
  total_buys: number
  total_sells: number
  total_invested: string
  total_withdrawn: string
  total_fees: string
  unique_assets: number
}
