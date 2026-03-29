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
import { StatCard } from "@/components/shared/stat-card"
import type { RebalancingResponse, RebalancingAction } from "@/types"

interface ActionsTableProps {
  data: RebalancingResponse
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

export function ActionsTable({ data }: ActionsTableProps) {
  const buyCount = data.actions.filter((a) => a.action === "buy").length
  const sellCount = data.actions.filter((a) => a.action === "sell").length
  const holdCount = data.actions.filter((a) => a.action === "hold").length

  return (
    <div className="flex flex-col gap-4">
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
        <StatCard
          label="Expected Return"
          value={
            data.expected_return !== null
              ? `${(data.expected_return * 100).toFixed(2)}%`
              : "N/A"
          }
          description="Post-rebalancing estimate"
        />
        <StatCard
          label="Expected Risk"
          value={
            data.expected_risk !== null
              ? `${(data.expected_risk * 100).toFixed(2)}%`
              : "N/A"
          }
          description="Annualized volatility"
        />
        <StatCard
          label="Actions"
          value={String(data.actions.length)}
          description={`${buyCount} buy · ${sellCount} sell · ${holdCount} hold`}
        />
      </div>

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
              {data.actions.map((action) => (
                <TableRow key={action.symbol}>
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
              ))}
            </TableBody>
          </Table>
        </CardContent>
      </Card>

      {data.reasoning && (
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
