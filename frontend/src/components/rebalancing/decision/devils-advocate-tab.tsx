import { AlertTriangle } from "lucide-react"
import { Badge } from "@/components/ui/badge"
import { Separator } from "@/components/ui/separator"
import { cn } from "@/lib/utils"
import { LLMStatusNote } from "./llm-status-note"
import type { DevilsAdvocateResult, Severity } from "@/types"

interface DevilsAdvocateTabProps {
  devils: DevilsAdvocateResult
  onSelectTicker: (ticker: string) => void
}

const SEVERITY_TONE: Record<Severity, string> = {
  high: "bg-red-500/10 text-red-600 border-red-500/20",
  medium: "bg-amber-500/10 text-amber-600 border-amber-500/20",
  low: "bg-muted text-muted-foreground border-border",
}

export function DevilsAdvocateTab({ devils, onSelectTicker }: DevilsAdvocateTabProps) {
  const { challenges, sector_risks, llm_status } = devils

  if (challenges.length === 0 && sector_risks.length === 0) {
    return (
      <div className="flex flex-col gap-3">
        <LLMStatusNote status={llm_status} />
        <p className="text-sm text-muted-foreground italic">
          No contrarian challenges raised.
        </p>
      </div>
    )
  }

  return (
    <div className="flex flex-col gap-4">
      <LLMStatusNote status={llm_status} />

      {sector_risks.length > 0 && (
        <div className="flex flex-col gap-1.5">
          <p className="text-xs text-muted-foreground">Sector risks</p>
          <ul className="flex flex-col gap-1.5 text-sm">
            {sector_risks.map((risk, i) => (
              <li
                key={`${risk.sector ?? ""}-${i}`}
                className="flex gap-2 items-start"
              >
                <AlertTriangle
                  className={cn(
                    "size-3.5 shrink-0 mt-0.5",
                    risk.severity === "high"
                      ? "text-red-500"
                      : risk.severity === "medium"
                        ? "text-amber-500"
                        : "text-muted-foreground"
                  )}
                />
                <span className="flex-1">{risk.text}</span>
                <Badge
                  variant="outline"
                  className={cn("text-[10px] shrink-0", SEVERITY_TONE[risk.severity])}
                >
                  {risk.severity}
                </Badge>
              </li>
            ))}
          </ul>
        </div>
      )}

      {challenges.length > 0 && sector_risks.length > 0 && <Separator />}

      {challenges.length > 0 && (
        <div className="flex flex-col gap-2">
          <p className="text-xs text-muted-foreground">Per-ticker challenges</p>
          <div className="flex flex-col gap-2">
            {challenges.map((challenge) => (
              <button
                key={challenge.ticker}
                onClick={() => onSelectTicker(challenge.ticker)}
                className="flex flex-col gap-1.5 rounded-md border border-border bg-card p-3 text-left transition-colors hover:bg-accent/40 cursor-pointer"
              >
                <div className="flex items-center gap-2">
                  <span className="font-mono font-medium">{challenge.ticker}</span>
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
                  <p className="text-xs text-muted-foreground italic">
                    “{challenge.headline_context}”
                  </p>
                )}
              </button>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}
