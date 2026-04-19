import { ShieldAlert } from "lucide-react"
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import { Badge } from "@/components/ui/badge"
import { cn } from "@/lib/utils"
import { LLMStatusNote } from "./llm-status-note"
import type { Confidence, TimingChoice, TimingResult } from "@/types"

interface TimingTabProps {
  timing: TimingResult
  onSelectTicker: (ticker: string) => void
}

const DECISION_TONE: Record<TimingChoice, string> = {
  Buy: "bg-emerald-500/10 text-emerald-600 border-emerald-500/20",
  Hold: "bg-muted text-muted-foreground border-border",
  Sell: "bg-red-500/10 text-red-600 border-red-500/20",
  Avoid: "bg-red-500/10 text-red-600 border-red-500/20",
}

const CONFIDENCE_TONE: Record<Confidence, string> = {
  High: "text-emerald-600",
  Medium: "text-muted-foreground",
  Low: "text-amber-600",
}

export function TimingTab({ timing, onSelectTicker }: TimingTabProps) {
  if (timing.decisions.length === 0) {
    return (
      <div className="flex flex-col gap-3">
        <LLMStatusNote status={timing.llm_status} />
        <p className="text-sm text-muted-foreground">
          No timing decisions available for this portfolio.
        </p>
      </div>
    )
  }

  return (
    <div className="flex flex-col gap-3">
      <LLMStatusNote status={timing.llm_status} />
      <Table>
        <TableHeader>
          <TableRow>
            <TableHead>Ticker</TableHead>
            <TableHead>Decision</TableHead>
            <TableHead>Confidence</TableHead>
            <TableHead>Drivers</TableHead>
            <TableHead>Justification</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {timing.decisions.map((decision) => (
            <TableRow
              key={decision.ticker}
              onClick={() => onSelectTicker(decision.ticker)}
              onKeyDown={(e) => {
                if (e.key === "Enter" || e.key === " ") {
                  e.preventDefault()
                  onSelectTicker(decision.ticker)
                }
              }}
              role="button"
              tabIndex={0}
              aria-label={`Open timing detail for ${decision.ticker}`}
              className="cursor-pointer focus:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-1"
            >
              <TableCell className="font-mono font-medium align-top">
                <div className="flex items-center gap-1.5">
                  {decision.ticker}
                  {decision.guardrail_triggered && (
                    <ShieldAlert
                      className="size-3.5 text-amber-500"
                      aria-label="guardrail override"
                    />
                  )}
                </div>
              </TableCell>
              <TableCell className="align-top">
                <div className="flex flex-col gap-1">
                  <Badge
                    variant="outline"
                    className={cn("w-fit text-[10px]", DECISION_TONE[decision.decision])}
                  >
                    {decision.decision}
                  </Badge>
                  {decision.guardrail_triggered && (
                    <span className="text-[10px] font-mono text-amber-600">
                      LLM said {decision.llm_decision}
                    </span>
                  )}
                </div>
              </TableCell>
              <TableCell className="align-top">
                <span className={cn("text-xs", CONFIDENCE_TONE[decision.confidence])}>
                  {decision.confidence}
                </span>
              </TableCell>
              <TableCell className="align-top max-w-xs">
                <div className="flex flex-wrap gap-1">
                  {decision.key_drivers.slice(0, 3).map((driver) => (
                    <Badge
                      key={driver}
                      variant="outline"
                      className="text-[10px] font-normal"
                    >
                      {driver}
                    </Badge>
                  ))}
                </div>
              </TableCell>
              <TableCell className="text-xs text-muted-foreground max-w-md align-top">
                <p className="line-clamp-2">{decision.justification}</p>
              </TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </div>
  )
}
