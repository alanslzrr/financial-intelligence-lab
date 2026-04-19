"use client"

import { AlertTriangle, CheckCircle2, Info } from "lucide-react"

import { Badge } from "@/components/ui/badge"
import { Card, CardContent } from "@/components/ui/card"
import {
  Tooltip,
  TooltipContent,
  TooltipProvider,
  TooltipTrigger,
} from "@/components/ui/tooltip"
import type { ScoutRunSummary } from "@/types"

const PROFILE_LABEL: Record<ScoutRunSummary["risk_profile"], string> = {
  CONSERVATIVE: "Conservative",
  MODERATE: "Moderate",
  AGGRESSIVE: "Aggressive",
}

interface RunSummaryProps {
  summary: ScoutRunSummary
  createdAt: string
}

export function RunSummary({ summary, createdAt }: RunSummaryProps) {
  const toggles = [
    { label: "Sentiment", on: summary.use_sentiment },
    { label: "Prediction", on: summary.use_prediction },
    { label: "Fundamentals", on: summary.use_fundamentals },
    { label: "News", on: summary.use_news },
  ]

  // backend already returns a date-only string. avoid new Date() here:
  // in UTC-negative timezones it would shift the day back by one.
  const dataAsOf = summary.data_as_of ?? "N/A"

  return (
    <div className="flex flex-col gap-4">
      <TooltipProvider>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
          <Card>
            <CardContent className="p-6">
              <div className="flex items-center gap-1.5">
                <p className="text-sm text-muted-foreground">Universe</p>
                <Tooltip>
                  <TooltipTrigger>
                    <Info className="size-3.5 text-muted-foreground/60" />
                  </TooltipTrigger>
                  <TooltipContent>
                    Tickers we pulled, evaluated and finally shortlisted after
                    the risk-profile scoring.
                  </TooltipContent>
                </Tooltip>
              </div>
              <p className="mt-1 text-2xl font-bold font-mono tracking-tight">
                {summary.evaluated_count}
                <span className="text-sm text-muted-foreground">
                  {" "}/ {summary.universe_size}
                </span>
              </p>
              <p className="mt-1 text-xs text-muted-foreground">
                {summary.universe_label ?? "Evaluated tickers"}
              </p>
              <div className="mt-2 flex flex-wrap gap-1.5">
                {summary.excluded_count > 0 && (
                  <Badge variant="outline" className="text-[10px]">
                    excluded {summary.excluded_count}
                  </Badge>
                )}
                {summary.degraded_count > 0 && (
                  <Badge variant="outline" className="text-[10px]">
                    degraded {summary.degraded_count}
                  </Badge>
                )}
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardContent className="p-6">
              <p className="text-sm text-muted-foreground">Shortlist</p>
              <p className="mt-1 text-2xl font-bold font-mono tracking-tight">
                {summary.shortlist_count}
              </p>
              <p className="mt-1 text-xs text-muted-foreground">
                Risk profile:{" "}
                <span className="text-foreground">
                  {PROFILE_LABEL[summary.risk_profile]}
                </span>
              </p>
              <div className="mt-2 flex flex-wrap gap-1.5">
                {toggles.map((toggle) => (
                  <Badge
                    key={toggle.label}
                    variant={toggle.on ? "secondary" : "outline"}
                    className="text-[10px]"
                  >
                    {toggle.label}
                    {!toggle.on && " (off)"}
                  </Badge>
                ))}
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardContent className="p-6">
              <div className="flex items-center gap-1.5">
                <p className="text-sm text-muted-foreground">Data freshness</p>
                <Tooltip>
                  <TooltipTrigger>
                    <Info className="size-3.5 text-muted-foreground/60" />
                  </TooltipTrigger>
                  <TooltipContent>
                    Oldest &quot;as of&quot; date across all evaluated tickers. A recent
                    date means live data; a stale date means we fell back to
                    cached history.
                  </TooltipContent>
                </Tooltip>
              </div>
              <p className="mt-1 text-2xl font-bold font-mono tracking-tight">
                {dataAsOf}
              </p>
              <div className="mt-2 flex items-center gap-1.5">
                {summary.llm_status === "ok" ? (
                  <>
                    <CheckCircle2 className="size-3.5 text-emerald-500" />
                    <span className="text-[10px] text-emerald-600">
                      Shortlist reasoning available
                    </span>
                  </>
                ) : (
                  <>
                    <AlertTriangle className="size-3.5 text-amber-500" />
                    <span className="text-[10px] text-amber-600">
                      Shortlist reasoning unavailable — deterministic scoring only
                    </span>
                  </>
                )}
              </div>
              <p className="mt-2 text-[10px] text-muted-foreground">
                Run: {new Date(createdAt).toLocaleString()}
              </p>
            </CardContent>
          </Card>
        </div>
      </TooltipProvider>

      {summary.summary_text && (
        <Card>
          <CardContent className="p-4">
            <p className="text-xs uppercase tracking-wide text-muted-foreground">
              Run overview
            </p>
            <p className="mt-1 text-sm leading-relaxed">
              {summary.summary_text}
            </p>
          </CardContent>
        </Card>
      )}
    </div>
  )
}
