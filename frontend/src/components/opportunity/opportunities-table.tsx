"use client"

import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
} from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import { cn } from "@/lib/utils"
import type { Opportunity, OpportunityDecision } from "@/types"

interface OpportunitiesTableProps {
  opportunities: Opportunity[]
  onSelect: (opportunityId: string) => void
  selectedId: string | null
}

const DECISION_LABEL: Record<OpportunityDecision, string> = {
  BUY_CANDIDATE: "Model buy candidate",
  WATCH: "Watch",
  AVOID: "Avoid",
  INSUFFICIENT_CONVICTION: "Insufficient",
}

const DECISION_TONE: Record<OpportunityDecision, string> = {
  BUY_CANDIDATE: "bg-emerald-500/10 text-emerald-700 border-emerald-500/30",
  WATCH: "bg-amber-500/10 text-amber-700 border-amber-500/30",
  AVOID: "bg-red-500/10 text-red-700 border-red-500/30",
  INSUFFICIENT_CONVICTION:
    "bg-muted text-muted-foreground border-border",
}

export function OpportunitiesTable({
  opportunities,
  onSelect,
  selectedId,
}: OpportunitiesTableProps) {
  if (opportunities.length === 0) {
    return (
      <Card>
        <CardContent className="p-6 text-sm text-muted-foreground">
          No opportunities cleared the quality bar for this run. Try a
          different risk profile, enable more signals, or widen the universe.
        </CardContent>
      </Card>
    )
  }

  return (
    <Card>
      <CardHeader className="pb-2">
        <CardTitle className="text-sm font-medium text-muted-foreground">
          Ranked Opportunities
        </CardTitle>
      </CardHeader>
      <CardContent className="p-0">
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead className="w-10">#</TableHead>
              <TableHead>Symbol</TableHead>
              <TableHead>Sector</TableHead>
              <TableHead>Decision</TableHead>
              <TableHead className="text-right font-mono">Score</TableHead>
              <TableHead className="text-right font-mono">Decision conf.</TableHead>
              <TableHead className="text-right font-mono">
                5D forecast
              </TableHead>
              <TableHead className="text-right font-mono">Risk</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {opportunities.map((opp) => {
              const isSelected = opp.id === selectedId
              const handleClick = () => onSelect(opp.id)
              return (
                <TableRow
                  key={opp.id}
                  onClick={handleClick}
                  onKeyDown={(e) => {
                    if (e.key === "Enter" || e.key === " ") {
                      e.preventDefault()
                      handleClick()
                    }
                  }}
                  role="button"
                  tabIndex={0}
                  aria-label={`Open details for ${opp.symbol}`}
                  className={cn(
                    "cursor-pointer focus:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-1",
                    isSelected && "bg-muted"
                  )}
                >
                  <TableCell className="text-muted-foreground font-mono">
                    {opp.rank}
                  </TableCell>
                  <TableCell className="font-mono font-medium">
                    {opp.symbol}
                  </TableCell>
                  <TableCell className="text-xs text-muted-foreground">
                    {opp.sector ?? "—"}
                  </TableCell>
                  <TableCell>
                    <Badge
                      variant="outline"
                      className={cn("text-[10px]", DECISION_TONE[opp.decision])}
                    >
                      {DECISION_LABEL[opp.decision]}
                    </Badge>
                  </TableCell>
                  <TableCell className="text-right font-mono">
                    {opp.opportunity_score.toFixed(2)}
                  </TableCell>
                  <TableCell className="text-right font-mono">
                    {(opp.confidence * 100).toFixed(0)}%
                  </TableCell>
                  <TableCell className="text-right font-mono">
                    {opp.expected_return_proxy !== null
                      ? `${(opp.expected_return_proxy * 100).toFixed(2)}%`
                      : "—"}
                  </TableCell>
                  <TableCell className="text-right font-mono">
                    {opp.scores.risk.toFixed(2)}
                  </TableCell>
                </TableRow>
              )
            })}
          </TableBody>
        </Table>
      </CardContent>
    </Card>
  )
}
