import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"
import { Separator } from "@/components/ui/separator"
import { LLMStatusNote } from "./llm-status-note"
import type { FinalDecisionReport } from "@/types"

interface FinalReportCardProps {
  report: FinalDecisionReport
}

const BIAS_LABELS: Record<string, string> = {
  overfitting: "Overfitting",
  confirmation: "Confirmation bias",
  coverage_bias: "Coverage bias",
  insufficient_history: "Insufficient history",
  lookahead: "Lookahead",
  downside_risk: "Downside risk",
  unsupported_signal: "Unsupported signal",
}

export function FinalReportCard({ report }: FinalReportCardProps) {
  const paragraphs = report.portfolio_rationale
    .split(/\n{2,}/)
    .map((p) => p.trim())
    .filter(Boolean)

  return (
    <Card>
      <CardHeader className="pb-2">
        <CardTitle className="text-sm font-medium text-muted-foreground">
          Portfolio rationale
        </CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-4">
        <LLMStatusNote status={report.llm_status} />

        <div className="flex flex-col gap-3 text-sm leading-relaxed">
          {paragraphs.length > 0 ? (
            paragraphs.map((p, i) => <p key={i}>{p}</p>)
          ) : (
            <p className="text-muted-foreground italic">No rationale available.</p>
          )}
        </div>

        {report.bias_controls_applied.length > 0 && (
          <>
            <Separator />
            <div>
              <p className="mb-2 text-xs text-muted-foreground">
                Bias controls applied
              </p>
              <div className="flex flex-wrap gap-1.5">
                {report.bias_controls_applied.map((bias) => (
                  <Badge key={bias} variant="secondary" className="text-[10px]">
                    {BIAS_LABELS[bias] ?? bias}
                  </Badge>
                ))}
              </div>
            </div>
          </>
        )}

        {report.excluded_tickers.length > 0 && (
          <>
            <Separator />
            <div>
              <p className="mb-2 text-xs text-muted-foreground">
                Excluded tickers
              </p>
              <ul className="flex flex-col gap-1.5 text-sm">
                {report.excluded_tickers.map((item) => (
                  <li key={item.ticker} className="flex gap-2">
                    <span className="font-mono font-medium shrink-0">
                      {item.ticker}
                    </span>
                    <span className="text-muted-foreground">— {item.reason}</span>
                  </li>
                ))}
              </ul>
            </div>
          </>
        )}
      </CardContent>
    </Card>
  )
}
