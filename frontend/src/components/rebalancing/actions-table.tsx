import { Info, ArrowRight, CheckCircle2, AlertTriangle } from "lucide-react"
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import { Badge } from "@/components/ui/badge"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import {
  Tooltip,
  TooltipTrigger,
  TooltipContent,
  TooltipProvider,
} from "@/components/ui/tooltip"
import type { RebalancingResponse, RebalancingAction } from "@/types"

interface ActionsTableProps {
  data: RebalancingResponse
  onRowClick?: (symbol: string) => void
}

function ActionBadge({ action }: { action: RebalancingAction["action"] }) {
  if (action === "buy") {
    return <Badge variant="secondary">Buy</Badge>
  }
  if (action === "sell") {
    return <Badge variant="outline">Sell</Badge>
  }
  return <Badge variant="outline">Hold</Badge>
}

const SIGNAL_LABELS: Record<string, string> = {
  technical: "Technical Momentum",
  sentiment: "FinBERT Sentiment",
  prediction: "LSTM Prediction",
}

export function ActionsTable({ data, onRowClick }: ActionsTableProps) {
  const buyCount = data.actions.filter((a) => a.action === "buy").length
  const sellCount = data.actions.filter((a) => a.action === "sell").length
  const holdCount = data.actions.filter((a) => a.action === "hold").length

  const hasSharpe =
    data.sharpe_before !== null &&
    data.sharpe_before !== undefined &&
    data.sharpe_after !== null &&
    data.sharpe_after !== undefined

  const sharpeImproved = hasSharpe && data.sharpe_after! > data.sharpe_before!

  return (
    <div className="flex flex-col gap-4">
      <TooltipProvider>
        {/* Row 1: Sharpe + Signals + Constraints */}
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
          {/* Sharpe Ratio Before → After */}
          <Card>
            <CardContent className="p-6">
              <div className="flex items-center gap-1.5">
                <p className="text-sm text-muted-foreground">Sharpe Ratio</p>
                <Tooltip>
                  <TooltipTrigger>
                    <Info className="size-3.5 text-muted-foreground/60" />
                  </TooltipTrigger>
                  <TooltipContent>
                    Risk-adjusted return. Higher is better. Shows the improvement from current allocation to the optimized target.
                  </TooltipContent>
                </Tooltip>
              </div>
              {hasSharpe ? (
                <div className="mt-1 flex items-center gap-2">
                  <span className="text-xl font-bold font-mono tracking-tight text-muted-foreground">
                    {data.sharpe_before!.toFixed(3)}
                  </span>
                  <ArrowRight className={`size-4 ${sharpeImproved ? "text-emerald-500" : "text-red-500"}`} />
                  <span className={`text-xl font-bold font-mono tracking-tight ${sharpeImproved ? "text-emerald-500" : "text-red-500"}`}>
                    {data.sharpe_after!.toFixed(3)}
                  </span>
                </div>
              ) : (
                <p className="mt-1 text-2xl font-bold font-mono tracking-tight">N/A</p>
              )}
              <p className="mt-1 text-xs text-muted-foreground">Before → After</p>
            </CardContent>
          </Card>

          {/* Signals Used */}
          <Card>
            <CardContent className="p-6">
              <p className="text-sm text-muted-foreground">Signals Used</p>
              <div className="mt-2 flex flex-wrap gap-1.5">
                {(data.signals_used ?? []).length > 0 ? (
                  data.signals_used.map((signal) => (
                    <Badge key={signal} variant="secondary" className="text-[10px]">
                      {SIGNAL_LABELS[signal] ?? signal}
                    </Badge>
                  ))
                ) : (
                  <span className="text-sm text-muted-foreground">None</span>
                )}
              </div>
              <p className="mt-2 text-xs text-muted-foreground">
                Factors driving the recommendation
              </p>
            </CardContent>
          </Card>

          {/* Constraints + Actions */}
          <Card>
            <CardContent className="p-6">
              <div className="flex items-center gap-1.5">
                <p className="text-sm text-muted-foreground">Actions</p>
                <Tooltip>
                  <TooltipTrigger>
                    <Info className="size-3.5 text-muted-foreground/60" />
                  </TooltipTrigger>
                  <TooltipContent>
                    Number of trades needed to reach the optimized target allocation.
                  </TooltipContent>
                </Tooltip>
              </div>
              <p className="mt-1 text-2xl font-bold font-mono tracking-tight">
                {data.actions.length}
              </p>
              <p className="mt-1 text-xs text-muted-foreground">
                {buyCount} buy · {sellCount} sell · {holdCount} hold
              </p>
              <div className="mt-2 flex items-center gap-1">
                {data.all_constraints_satisfied && data.constraint_check_passed ? (
                  <>
                    <CheckCircle2 className="size-3.5 text-emerald-500" />
                    <span className="text-[10px] text-emerald-600">Constraints certified</span>
                  </>
                ) : (
                  <>
                    <AlertTriangle className="size-3.5 text-amber-500" />
                    <span className="text-[10px] text-amber-600">Constraints need review</span>
                  </>
                )}
              </div>
              <div className="mt-2 flex flex-wrap gap-1.5">
                {data.solver_status && (
                  <Badge variant="outline" className="text-[10px]">
                    {data.solver_status}
                  </Badge>
                )}
                {data.constraint_violations.map((violation) => (
                  <Badge key={violation} variant="secondary" className="text-[10px]">
                    {violation}
                  </Badge>
                ))}
              </div>
            </CardContent>
          </Card>
        </div>

        {/* Row 2: Expected Return + Risk */}
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <Card>
            <CardContent className="p-6">
              <div className="flex items-center gap-1.5">
                <p className="text-sm text-muted-foreground">Expected Return</p>
                <Tooltip>
                  <TooltipTrigger>
                    <Info className="size-3.5 text-muted-foreground/60" />
                  </TooltipTrigger>
                  <TooltipContent>
                    Annualized expected return based on historical performance of the optimized allocation.
                  </TooltipContent>
                </Tooltip>
              </div>
              <p className="mt-1 text-2xl font-bold font-mono tracking-tight">
                {data.expected_return !== null
                  ? `${(data.expected_return * 100).toFixed(2)}%`
                  : "N/A"}
              </p>
              <p className="mt-1 text-xs text-muted-foreground">Post-rebalancing estimate</p>
            </CardContent>
          </Card>

          <Card>
            <CardContent className="p-6">
              <div className="flex items-center gap-1.5">
                <p className="text-sm text-muted-foreground">Expected Risk</p>
                <Tooltip>
                  <TooltipTrigger>
                    <Info className="size-3.5 text-muted-foreground/60" />
                  </TooltipTrigger>
                  <TooltipContent>
                    Annualized portfolio volatility. Lower is less risky.
                  </TooltipContent>
                </Tooltip>
              </div>
              <p className="mt-1 text-2xl font-bold font-mono tracking-tight">
                {data.expected_risk !== null
                  ? `${(data.expected_risk * 100).toFixed(2)}%`
                  : "N/A"}
              </p>
              <p className="mt-1 text-xs text-muted-foreground">Annualized volatility</p>
            </CardContent>
          </Card>
        </div>
      </TooltipProvider>

      <Card>
        <CardHeader className="pb-2">
          <CardTitle className="text-sm font-medium text-muted-foreground">
            Rebalancing Actions
          </CardTitle>
        </CardHeader>
        <CardContent className="p-0">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Symbol</TableHead>
                <TableHead>Action</TableHead>
                <TableHead className="text-right font-mono">Current</TableHead>
                <TableHead className="text-right font-mono">Target</TableHead>
                <TableHead className="text-right font-mono">Delta</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {data.actions.map((action) => {
                const handleActivate = onRowClick
                  ? () => onRowClick(action.symbol)
                  : undefined
                return (
                <TableRow
                  key={action.symbol}
                  onClick={handleActivate}
                  onKeyDown={
                    handleActivate
                      ? (e) => {
                          if (e.key === "Enter" || e.key === " ") {
                            e.preventDefault()
                            handleActivate()
                          }
                        }
                      : undefined
                  }
                  role={handleActivate ? "button" : undefined}
                  tabIndex={handleActivate ? 0 : undefined}
                  className={
                    handleActivate
                      ? "cursor-pointer focus:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-1"
                      : undefined
                  }
                  aria-label={
                    handleActivate
                      ? `Open details for ${action.symbol}`
                      : undefined
                  }
                >
                  <TableCell className="font-mono font-medium">
                    {action.symbol}
                  </TableCell>
                  <TableCell>
                    <ActionBadge action={action.action} />
                  </TableCell>
                  <TableCell className="text-right font-mono">
                    {(action.current_weight * 100).toFixed(2)}%
                  </TableCell>
                  <TableCell className="text-right font-mono">
                    {(action.target_weight * 100).toFixed(2)}%
                  </TableCell>
                  <TableCell className="text-right font-mono">
                    {action.delta >= 0 ? "+" : ""}
                    {(action.delta * 100).toFixed(2)}%
                  </TableCell>
                </TableRow>
                )
              })}
            </TableBody>
          </Table>
        </CardContent>
      </Card>

      {/* hide the short optimizer reasoning when the explained-plan is
          rendering its own, richer portfolio_rationale. onRowClick is the
          signal that we're embedded inside ExplainedPlan. */}
      {data.reasoning && !onRowClick && (
        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm font-medium text-muted-foreground">
              AI Reasoning
            </CardTitle>
          </CardHeader>
          <CardContent className="p-4 pt-0">
            <p className="text-sm text-foreground leading-relaxed">
              {data.reasoning}
            </p>
          </CardContent>
        </Card>
      )}
    </div>
  )
}
