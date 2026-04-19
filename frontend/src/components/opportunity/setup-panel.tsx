"use client"

import * as React from "react"
import { Info } from "lucide-react"

import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Checkbox } from "@/components/ui/checkbox"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import { Separator } from "@/components/ui/separator"
import {
  Tooltip,
  TooltipContent,
  TooltipProvider,
  TooltipTrigger,
} from "@/components/ui/tooltip"

import type {
  PortfolioResponse,
  RiskProfile,
  ScoutRequest,
  UniverseKind,
  UniverseMeta,
} from "@/types"

// labels + one-line tooltip per risk profile. we describe horizon and
// drawdown as operational criteria, not forecasts — that matches the spec.
const RISK_PROFILE_HINTS: Record<RiskProfile, { title: string; hint: string }> = {
  CONSERVATIVE: {
    title: "Conservative",
    hint: "Penalizes drawdown, high beta, volatility, negative news and thin coverage. Needs stronger agreement across signals to flag something as Buy.",
  },
  MODERATE: {
    title: "Moderate",
    hint: "Balances technicals, fundamentals, sentiment, prediction and risk. No single signal dominates the ranking.",
  },
  AGGRESSIVE: {
    title: "Aggressive",
    hint: "Tolerates more volatility when momentum or prediction agree. Keeps hard guardrails so deep drawdowns are still flagged as Avoid.",
  },
}

interface SetupPanelProps {
  meta?: UniverseMeta
  metaLoading?: boolean
  portfolios: PortfolioResponse[]
  portfoliosLoading?: boolean
  isRunning: boolean
  onRun: (payload: ScoutRequest) => void
}

// default signal toggles — all on, per spec
const DEFAULT_TOGGLES = {
  use_sentiment: true,
  use_prediction: true,
  use_fundamentals: true,
  use_news: true,
}

export function SetupPanel({
  meta,
  metaLoading,
  portfolios,
  portfoliosLoading,
  isRunning,
  onRun,
}: SetupPanelProps) {
  const [universeKind, setUniverseKind] = React.useState<UniverseKind>("SP52")
  const [sector, setSector] = React.useState<string>("")
  const [portfolioId, setPortfolioId] = React.useState<string>("")
  const [manualTickersInput, setManualTickersInput] = React.useState<string>("")
  const [riskProfile, setRiskProfile] = React.useState<RiskProfile>("MODERATE")
  const [toggles, setToggles] = React.useState(DEFAULT_TOGGLES)

  // default sector once the meta arrives so the select has a value
  React.useEffect(() => {
    if (meta?.sectors && meta.sectors.length > 0 && !sector) {
      setSector(meta.sectors[0])
    }
  }, [meta, sector])

  React.useEffect(() => {
    if (portfolios.length > 0 && !portfolioId) {
      setPortfolioId(portfolios[0].id)
    }
  }, [portfolios, portfolioId])

  const canSubmit = React.useMemo(() => {
    if (isRunning) return false
    if (universeKind === "SECTOR") return Boolean(sector)
    if (universeKind === "PORTFOLIO") return Boolean(portfolioId)
    if (universeKind === "MANUAL") {
      const count = parseTickers(manualTickersInput).length
      return count > 0
    }
    return true
  }, [isRunning, universeKind, sector, portfolioId, manualTickersInput])

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    if (!canSubmit) return

    const payload: ScoutRequest = {
      universe_kind: universeKind,
      risk_profile: riskProfile,
      ...toggles,
    }
    if (universeKind === "SECTOR") payload.sector = sector
    if (universeKind === "PORTFOLIO") payload.portfolio_id = portfolioId || null
    if (universeKind === "MANUAL") {
      payload.tickers = parseTickers(manualTickersInput)
    }

    onRun(payload)
  }

  return (
    <Card>
      <CardHeader className="pb-3">
        <CardTitle className="text-sm font-medium text-muted-foreground">
          Scout Setup
        </CardTitle>
      </CardHeader>
      <CardContent>
        <form onSubmit={handleSubmit} className="flex flex-col gap-6">
          {/* universe selection */}
          <section className="flex flex-col gap-2">
            <Label className="text-xs text-muted-foreground">Universe</Label>
            <RadioGroup
              value={universeKind}
              onValueChange={(value) => {
                if (value) setUniverseKind(value as UniverseKind)
              }}
              className="grid grid-cols-1 gap-2 sm:grid-cols-2"
            >
              <UniverseRadio
                value="SP52"
                label="52-ticker universe"
                description={
                  meta
                    ? `The research universe across ${meta.sectors.length} sectors.`
                    : "The research universe used by the notebooks."
                }
              />
              <UniverseRadio
                value="SECTOR"
                label="Sector"
                description="Focus on a single sector of the research universe."
              />
              <UniverseRadio
                value="PORTFOLIO"
                label="Current portfolio"
                description="Score the assets already held in a portfolio."
              />
              <UniverseRadio
                value="MANUAL"
                label="Manual ticker list"
                description="Provide your own list (max 40 tickers)."
              />
            </RadioGroup>
          </section>

          {/* universe-specific sub-inputs */}
          {universeKind === "SECTOR" && (
            <div className="flex flex-col gap-1.5">
              <Label className="text-xs text-muted-foreground">Sector</Label>
              <Select
                value={sector}
                onValueChange={(value) => {
                  if (value !== null) setSector(value)
                }}
              >
                <SelectTrigger className="w-60">
                  <SelectValue
                    placeholder={metaLoading ? "Loading sectors…" : "Choose sector"}
                  />
                </SelectTrigger>
                <SelectContent>
                  {(meta?.sectors ?? []).map((name) => (
                    <SelectItem key={name} value={name}>
                      {name}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
          )}

          {universeKind === "PORTFOLIO" && (
            <div className="flex flex-col gap-1.5">
              <Label className="text-xs text-muted-foreground">Portfolio</Label>
              <Select
                value={portfolioId}
                onValueChange={(value) => {
                  if (value !== null) setPortfolioId(value)
                }}
              >
                <SelectTrigger className="w-64">
                  <SelectValue
                    placeholder={
                      portfoliosLoading ? "Loading portfolios…" : "Choose portfolio"
                    }
                  />
                </SelectTrigger>
                <SelectContent>
                  {portfolios.map((portfolio) => (
                    <SelectItem key={portfolio.id} value={portfolio.id}>
                      {portfolio.name}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
              {!portfoliosLoading && portfolios.length === 0 && (
                <p className="text-xs text-muted-foreground">
                  Create a portfolio first to use this option.
                </p>
              )}
            </div>
          )}

          {universeKind === "MANUAL" && (
            <div className="flex flex-col gap-1.5">
              <Label className="text-xs text-muted-foreground">
                Tickers (comma or space separated)
              </Label>
              <Input
                value={manualTickersInput}
                onChange={(e) => setManualTickersInput(e.target.value)}
                placeholder="e.g. AAPL, MSFT, NVDA"
                className="font-mono max-w-xl"
              />
              <p className="text-xs text-muted-foreground">
                {parseTickers(manualTickersInput).length} ticker(s) detected
              </p>
            </div>
          )}

          <Separator />

          {/* risk profile */}
          <section className="flex flex-col gap-2">
            <Label className="text-xs text-muted-foreground">Risk profile</Label>
            <TooltipProvider delay={150}>
              <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
                {(Object.keys(RISK_PROFILE_HINTS) as RiskProfile[]).map((key) => {
                  const cfg = RISK_PROFILE_HINTS[key]
                  const active = riskProfile === key
                  return (
                    <Tooltip key={key}>
                      <TooltipTrigger
                        render={
                          <button
                            type="button"
                            onClick={() => setRiskProfile(key)}
                            className={`flex flex-col items-start gap-1 rounded-md border p-3 text-left transition-colors ${
                              active
                                ? "border-foreground/60 bg-muted"
                                : "border-border hover:bg-muted/50"
                            }`}
                          >
                            <span className="flex items-center gap-1.5 text-sm font-medium">
                              {cfg.title}
                              <Info className="size-3 text-muted-foreground/60" />
                            </span>
                            <span className="text-xs text-muted-foreground">
                              {key === "CONSERVATIVE" &&
                                "Defensive, penalizes risk"}
                              {key === "MODERATE" &&
                                "Balanced across all signals"}
                              {key === "AGGRESSIVE" &&
                                "Momentum and prediction heavy"}
                            </span>
                          </button>
                        }
                      />
                      <TooltipContent className="max-w-sm text-xs leading-relaxed">
                        {cfg.hint}
                      </TooltipContent>
                    </Tooltip>
                  )
                })}
              </div>
            </TooltipProvider>
          </section>

          <Separator />

          {/* signal toggles */}
          <section className="flex flex-col gap-2">
            <Label className="text-xs text-muted-foreground">Signals</Label>
            <p className="text-xs text-muted-foreground">
              Technicals, risk and freshness are always on. Turn the optional
              signals off if you want to see their impact on the ranking.
            </p>
            <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
              <SignalToggle
                label="Sentiment"
                value={toggles.use_sentiment}
                onChange={(v) =>
                  setToggles((prev) => ({ ...prev, use_sentiment: v }))
                }
              />
              <SignalToggle
                label="Prediction"
                value={toggles.use_prediction}
                onChange={(v) =>
                  setToggles((prev) => ({ ...prev, use_prediction: v }))
                }
              />
              <SignalToggle
                label="Fundamentals"
                value={toggles.use_fundamentals}
                onChange={(v) =>
                  setToggles((prev) => ({ ...prev, use_fundamentals: v }))
                }
              />
              <SignalToggle
                label="News"
                value={toggles.use_news}
                onChange={(v) =>
                  setToggles((prev) => ({ ...prev, use_news: v }))
                }
              />
            </div>
          </section>

          <div className="flex justify-end">
            <Button type="submit" disabled={!canSubmit}>
              {isRunning ? "Scouting…" : "Run Opportunity Scout"}
            </Button>
          </div>
        </form>
      </CardContent>
    </Card>
  )
}

// -----------------------------------------------------------------------
// helpers
// -----------------------------------------------------------------------

function parseTickers(raw: string): string[] {
  const tokens = raw
    .split(/[,\s]+/)
    .map((t) => t.trim().toUpperCase())
    .filter(Boolean)
  return Array.from(new Set(tokens))
}

function UniverseRadio({
  value,
  label,
  description,
}: {
  value: UniverseKind
  label: string
  description: string
}) {
  return (
    <label
      htmlFor={`universe-${value}`}
      className="flex cursor-pointer gap-3 rounded-md border border-border p-3 transition-colors hover:bg-muted/50 has-[:checked]:border-foreground/60 has-[:checked]:bg-muted"
    >
      <RadioGroupItem id={`universe-${value}`} value={value} className="mt-0.5" />
      <div className="flex flex-col gap-0.5">
        <span className="text-sm font-medium">{label}</span>
        <span className="text-xs text-muted-foreground">{description}</span>
      </div>
    </label>
  )
}

function SignalToggle({
  label,
  value,
  onChange,
}: {
  label: string
  value: boolean
  onChange: (v: boolean) => void
}) {
  return (
    <label
      htmlFor={`signal-${label.toLowerCase()}`}
      className="flex cursor-pointer items-center gap-2 rounded-md border border-border p-2 text-sm transition-colors hover:bg-muted/50"
    >
      <Checkbox
        id={`signal-${label.toLowerCase()}`}
        checked={value}
        onCheckedChange={(checked) => onChange(checked === true)}
      />
      <span>{label}</span>
    </label>
  )
}
