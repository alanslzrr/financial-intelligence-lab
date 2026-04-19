import { AlertTriangle, CheckCircle2 } from "lucide-react"
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
} from "@/components/ui/sheet"
import { Badge } from "@/components/ui/badge"
import { Separator } from "@/components/ui/separator"
import { cn } from "@/lib/utils"
import type {
  DecisionExplainResponse,
  RebalancingAction,
  Severity,
  TimingChoice,
} from "@/types"

interface TickerDrawerProps {
  ticker: string | null
  decision: DecisionExplainResponse | null
  actions: RebalancingAction[]
  onClose: () => void
}

const DECISION_TONE: Record<TimingChoice, string> = {
  Buy: "text-emerald-600",
  Hold: "text-muted-foreground",
  Sell: "text-red-600",
  Avoid: "text-red-600",
}

const SEVERITY_TONE: Record<Severity, string> = {
  high: "bg-red-500/10 text-red-600 border-red-500/20",
  medium: "bg-amber-500/10 text-amber-600 border-amber-500/20",
  low: "bg-muted text-muted-foreground border-border",
}

export function TickerDrawer({
  ticker,
  decision,
  actions,
  onClose,
}: TickerDrawerProps) {
  const open = ticker !== null && decision !== null

  const timing = open
    ? decision.timing.decisions.find((d) => d.ticker === ticker)
    : undefined
  const bias = open
    ? decision.bias_gate.flags.find((f) => f.ticker === ticker)
    : undefined
  const challenge = open
    ? decision.devils_advocate.challenges.find((c) => c.ticker === ticker)
    : undefined
  const action = open ? actions.find((a) => a.symbol === ticker) : undefined
  const weightItem = open
    ? decision.final_report.weight_summary.find((w) => w.ticker === ticker)
    : undefined

  return (
    <Sheet
      open={open}
      onOpenChange={(next) => {
        if (!next) onClose()
      }}
    >
      <SheetContent side="right" className="w-full sm:max-w-md overflow-y-auto">
        <SheetHeader>
          <SheetTitle className="font-mono">{ticker ?? ""}</SheetTitle>
          <SheetDescription>
            Per-ticker breakdown of signals, timing, bias flags, and contrarian
            challenges.
          </SheetDescription>
        </SheetHeader>

        <div className="flex flex-col gap-5 px-4 pb-6">
          {action && (
            <section className="flex flex-col gap-2">
              <p className="text-xs text-muted-foreground">Weights</p>
              <div className="grid grid-cols-3 gap-3 text-sm">
                <WeightCell label="Current" value={action.current_weight} />
                <WeightCell label="Target" value={action.target_weight} />
                <WeightCell
                  label="Delta"
                  value={action.delta}
                  signed
                  tone={action.delta >= 0 ? "text-emerald-600" : "text-red-600"}
                />
              </div>
              <p className="text-xs text-muted-foreground capitalize">
                Action: {action.action}
              </p>
            </section>
          )}

          <Separator />

          <section className="flex flex-col gap-2">
            <div className="flex items-center gap-2">
              <p className="text-xs text-muted-foreground">Timing</p>
              {timing?.guardrail_triggered && (
                <Badge
                  variant="outline"
                  className="text-[10px] bg-amber-500/10 text-amber-600 border-amber-500/20"
                >
                  guardrail override
                </Badge>
              )}
            </div>
            {timing ? (
              <div className="flex flex-col gap-2">
                <div className="flex items-center gap-2">
                  <span className={cn("text-lg font-semibold", DECISION_TONE[timing.decision])}>
                    {timing.decision}
                  </span>
                  <span className="text-xs text-muted-foreground">
                    confidence {timing.confidence.toLowerCase()}
                  </span>
                </div>
                <p className="text-sm">{timing.justification}</p>

                {timing.key_drivers.length > 0 && (
                  <div className="flex flex-col gap-1">
                    <span className="text-[10px] text-muted-foreground uppercase tracking-wide">
                      Drivers
                    </span>
                    <div className="flex flex-wrap gap-1">
                      {timing.key_drivers.map((d) => (
                        <Badge
                          key={d}
                          variant="outline"
                          className="text-[10px] font-normal"
                        >
                          {d}
                        </Badge>
                      ))}
                    </div>
                  </div>
                )}

                {timing.caveats.length > 0 && (
                  <div className="flex flex-col gap-1">
                    <span className="text-[10px] text-muted-foreground uppercase tracking-wide">
                      Caveats
                    </span>
                    <ul className="text-xs text-muted-foreground list-disc pl-4">
                      {timing.caveats.map((c) => (
                        <li key={c}>{c}</li>
                      ))}
                    </ul>
                  </div>
                )}

                <div className="flex flex-col gap-0.5 text-[10px] font-mono text-muted-foreground">
                  <span>
                    allowed set: {timing.allowed_set.join(" · ")}
                  </span>
                  {timing.guardrail_triggered && (
                    <span className="text-amber-600">
                      LLM picked {timing.llm_decision} → forced to {timing.decision}
                    </span>
                  )}
                </div>

                {timing.guardrail_reasons.length > 0 && (
                  <div className="flex flex-col gap-0.5">
                    <span className="text-[10px] text-muted-foreground uppercase tracking-wide">
                      Guardrails
                    </span>
                    <ul className="text-xs text-muted-foreground list-disc pl-4">
                      {timing.guardrail_reasons.map((r) => (
                        <li key={r}>{r}</li>
                      ))}
                    </ul>
                  </div>
                )}
              </div>
            ) : (
              <p className="text-sm text-muted-foreground italic">
                No timing decision for this ticker.
              </p>
            )}
          </section>

          <Separator />

          <section className="flex flex-col gap-2">
            <p className="text-xs text-muted-foreground">Bias audit</p>
            {bias ? (
              <div className="flex flex-col gap-1.5">
                <Badge variant="outline" className="w-fit text-[10px]">
                  {bias.bias_type}
                </Badge>
                <p className="text-sm">{bias.reason}</p>
              </div>
            ) : (
              <div className="flex items-center gap-1.5 text-sm text-muted-foreground">
                <CheckCircle2 className="size-3.5 text-emerald-500" />
                No bias flag.
              </div>
            )}
          </section>

          <Separator />

          <section className="flex flex-col gap-2">
            <p className="text-xs text-muted-foreground">Devil&apos;s advocate</p>
            {challenge ? (
              <div className="flex flex-col gap-1.5">
                <div className="flex items-center gap-2">
                  <Badge
                    variant="outline"
                    className={cn("text-[10px]", SEVERITY_TONE[challenge.severity])}
                  >
                    {challenge.severity}
                  </Badge>
                  {challenge.recommended_adjustment !== null && (
                    <span className="font-mono text-xs text-muted-foreground">
                      Δ {challenge.recommended_adjustment >= 0 ? "+" : ""}
                      {(challenge.recommended_adjustment * 100).toFixed(1)}%
                    </span>
                  )}
                </div>
                <p className="text-sm">{challenge.issue}</p>
                {challenge.headline_context && (
                  <p className="text-xs italic text-muted-foreground">
                    “{challenge.headline_context}”
                  </p>
                )}
              </div>
            ) : (
              <p className="text-sm text-muted-foreground italic">
                No contrarian challenge raised.
              </p>
            )}
          </section>

          {weightItem && (
            <>
              <Separator />
              <section className="flex items-center gap-2 text-xs text-muted-foreground">
                <AlertTriangle className="size-3.5" />
                Reported confidence for this ticker: {weightItem.confidence}
              </section>
            </>
          )}
        </div>
      </SheetContent>
    </Sheet>
  )
}

function WeightCell({
  label,
  value,
  signed = false,
  tone,
}: {
  label: string
  value: number
  signed?: boolean
  tone?: string
}) {
  const prefix = signed && value >= 0 ? "+" : ""
  return (
    <div className="flex flex-col">
      <span className="text-[10px] text-muted-foreground">{label}</span>
      <span className={cn("font-mono font-semibold", tone)}>
        {prefix}
        {(value * 100).toFixed(2)}%
      </span>
    </div>
  )
}
