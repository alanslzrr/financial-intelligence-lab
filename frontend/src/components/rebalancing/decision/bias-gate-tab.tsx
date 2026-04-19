import { Badge } from "@/components/ui/badge"
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import { LLMStatusNote } from "./llm-status-note"
import type { BiasGateResult, BiasType } from "@/types"

interface BiasGateTabProps {
  bias: BiasGateResult
  onSelectTicker: (ticker: string) => void
}

const BIAS_LABELS: Record<BiasType, string> = {
  overfitting: "Overfitting",
  confirmation: "Confirmation bias",
  coverage_bias: "Coverage bias",
  insufficient_history: "Insufficient history",
  lookahead: "Lookahead",
  downside_risk: "Downside risk",
  unsupported_signal: "Unsupported signal",
}

export function BiasGateTab({ bias, onSelectTicker }: BiasGateTabProps) {
  return (
    <div className="flex flex-col gap-3">
      <LLMStatusNote status={bias.llm_status} />

      <p className="text-sm text-muted-foreground">{bias.summary}</p>

      {bias.flags.length === 0 ? (
        <p className="text-sm text-muted-foreground italic">
          No bias flags triggered.
        </p>
      ) : (
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>Ticker</TableHead>
              <TableHead>Bias type</TableHead>
              <TableHead>Reason</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {bias.flags.map((flag) => (
              <TableRow
                key={flag.ticker}
                onClick={() => onSelectTicker(flag.ticker)}
                onKeyDown={(e) => {
                  if (e.key === "Enter" || e.key === " ") {
                    e.preventDefault()
                    onSelectTicker(flag.ticker)
                  }
                }}
                role="button"
                tabIndex={0}
                aria-label={`Open bias detail for ${flag.ticker}`}
                className="cursor-pointer focus:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-1"
              >
                <TableCell className="font-mono font-medium">
                  {flag.ticker}
                </TableCell>
                <TableCell>
                  <Badge variant="outline" className="text-[10px]">
                    {BIAS_LABELS[flag.bias_type]}
                  </Badge>
                </TableCell>
                <TableCell className="text-xs text-muted-foreground">
                  {flag.reason}
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      )}
    </div>
  )
}
