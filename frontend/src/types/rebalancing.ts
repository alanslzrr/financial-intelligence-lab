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
  sharpe_before: number | null
  sharpe_after: number | null
  signals_used: string[]
  all_constraints_satisfied: boolean
  objective: string
  reasoning: string | null
  solver_status: string | null
  constraint_violations: string[]
  constraint_check_passed: boolean
}
