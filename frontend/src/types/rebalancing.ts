export interface AllocationConstraint {
  symbol: string
  min_weight: number
  max_weight: number
}

export interface RebalancingRequest {
  portfolio_id: string
  risk_tolerance: number
  constraints: AllocationConstraint[]
}

export interface RebalancingAction {
  symbol: string
  current_weight: number
  target_weight: number
  action: "buy" | "sell" | "hold"
  delta: number
}

export interface RebalancingResponse {
  portfolio_id: string
  actions: RebalancingAction[]
  expected_return: number | null
  expected_risk: number | null
  reasoning: string | null
}
