import { CheckCircle2, CircleAlert, ShieldAlert } from "lucide-react"
import { Card, CardContent } from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"
import { cn } from "@/lib/utils"
import type { DecisionExplainResponse, RecommendedAction } from "@/types"

interface ExecutiveSummaryProps {
  data: DecisionExplainResponse
}

const ACTION_COPY: Record<
  RecommendedAction,
  { label: string; description: string; icon: typeof CheckCircle2; tone: string }
> = {
  execute: {
    label: "Execute",
    description:
      "no severe challenges, sector breaches or bias flags — the plan is internally consistent",
    icon: CheckCircle2,
    tone: "text-emerald-500",
  },
  review: {
    label: "Review",
    description:
      "medium challenges, guardrail overrides, Sell calls with residual weight, or bias flags — inspect before acting",
    icon: CircleAlert,
    tone: "text-amber-500",
  },
  reject: {
    label: "Reject",
    description:
      "high-severity challenges, sector cap breaches, held tickers flagged Avoid, or ≥3 bias flags — do not execute as-is",
    icon: ShieldAlert,
    tone: "text-red-500",
  },
}

const SIGNAL_LABELS: Record<string, string> = {
  technical: "Technical",
  sentiment: "Sentiment",
  prediction: "Prediction",
  news: "News",
  llm_timing: "LLM Timing",
}

export function ExecutiveSummary({ data }: ExecutiveSummaryProps) {
  const { final_report, timing, bias_gate, devils_advocate } = data
  const guardrails = timing.decisions.filter((d) => d.guardrail_triggered).length
  const action = ACTION_COPY[final_report.recommended_action]
  const ActionIcon = action.icon
  const confidencePct = Math.round(final_report.mean_confidence * 100)

  return (
    <Card>
      <CardContent className="flex flex-col gap-4 p-6">
        <div className="flex flex-wrap items-start gap-4">
          <div className="flex items-center gap-3">
            <ActionIcon className={cn("size-8 shrink-0", action.tone)} />
            <div>
              <p className="text-sm text-muted-foreground">Recommended action</p>
              <p className={cn("text-2xl font-semibold tracking-tight", action.tone)}>
                {action.label}
              </p>
              <p className="mt-0.5 text-xs text-muted-foreground">{action.description}</p>
            </div>
          </div>

          <div className="ml-auto grid grid-cols-2 gap-x-6 gap-y-2 sm:grid-cols-4">
            <Metric label="Mean confidence" value={`${confidencePct}%`} />
            <Metric label="Guardrail overrides" value={guardrails} tone={guardrails > 0 ? "text-amber-500" : undefined} />
            <Metric label="Bias flags" value={bias_gate.flags.length} tone={bias_gate.flags.length > 0 ? "text-amber-500" : undefined} />
            <Metric label="Challenges" value={devils_advocate.challenges.length} tone={devils_advocate.challenges.length > 0 ? "text-amber-500" : undefined} />
          </div>
        </div>

        {final_report.signals_used.length > 0 && (
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-xs text-muted-foreground">Signals used:</span>
            {final_report.signals_used.map((signal) => (
              <Badge key={signal} variant="secondary" className="text-[10px]">
                {SIGNAL_LABELS[signal] ?? signal}
              </Badge>
            ))}
          </div>
        )}
      </CardContent>
    </Card>
  )
}

function Metric({
  label,
  value,
  tone,
}: {
  label: string
  value: string | number
  tone?: string
}) {
  return (
    <div className="flex flex-col">
      <span className="text-xs text-muted-foreground">{label}</span>
      <span className={cn("text-lg font-semibold font-mono tracking-tight", tone)}>
        {value}
      </span>
    </div>
  )
}
