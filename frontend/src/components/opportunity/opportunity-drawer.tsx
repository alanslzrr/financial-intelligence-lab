"use client"

import * as React from "react"
import { toast } from "sonner"
import { Send } from "lucide-react"

import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { ChatMessage, type Message as ChatKitMessage } from "@/components/ui/chat-message"
import { CopyButton } from "@/components/ui/copy-button"
import { Separator } from "@/components/ui/separator"
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
} from "@/components/ui/sheet"
import { Skeleton } from "@/components/ui/skeleton"
import { Textarea } from "@/components/ui/textarea"
import { TypingIndicator } from "@/components/ui/typing-indicator"
import { cn } from "@/lib/utils"

import {
  useAskOpportunityQuestion,
  useOpportunity,
  useOpportunityQuestions,
} from "@/hooks/use-opportunity-scout"
import type {
  Opportunity,
  OpportunityDecision,
  OpportunityQuestion,
  OpportunityReasoning,
  ScoreBreakdown,
  TickerSnapshot,
} from "@/types"

interface OpportunityDrawerProps {
  opportunityId: string | null
  onClose: () => void
}

const DECISION_LABEL: Record<OpportunityDecision, string> = {
  BUY_CANDIDATE: "Model buy candidate",
  WATCH: "Watch",
  AVOID: "Avoid",
  INSUFFICIENT_CONVICTION: "Insufficient conviction",
}

const DECISION_TONE: Record<OpportunityDecision, string> = {
  BUY_CANDIDATE: "bg-emerald-500/10 text-emerald-700 border-emerald-500/30",
  WATCH: "bg-amber-500/10 text-amber-700 border-amber-500/30",
  AVOID: "bg-red-500/10 text-red-700 border-red-500/30",
  INSUFFICIENT_CONVICTION: "bg-muted text-muted-foreground border-border",
}

export function OpportunityDrawer({
  opportunityId,
  onClose,
}: OpportunityDrawerProps) {
  const open = opportunityId !== null

  const { data: opportunity, isLoading } = useOpportunity(opportunityId)

  return (
    <Sheet
      open={open}
      onOpenChange={(next) => {
        if (!next) onClose()
      }}
    >
      <SheetContent
        side="right"
        className="w-full overflow-y-auto data-[side=right]:sm:max-w-[52rem] data-[side=right]:lg:max-w-[70rem] data-[side=right]:xl:max-w-[82rem]"
      >
        <SheetHeader>
          <SheetTitle className="font-mono text-xl">
            {opportunity?.symbol ?? "…"}
          </SheetTitle>
          <SheetDescription>
            Full breakdown for this opportunity plus a scoped chat that only
            reads the frozen run snapshot.
          </SheetDescription>
        </SheetHeader>

        <div className="flex flex-col gap-6 px-4 pb-8">
          {isLoading && <Skeleton className="h-80 w-full rounded-lg" />}
          {!isLoading && opportunity && (
            <OpportunityBody opportunity={opportunity} />
          )}
          {opportunityId && <ScopedChat opportunityId={opportunityId} />}
        </div>
      </SheetContent>
    </Sheet>
  )
}

// ---------------------------------------------------------------------------
// content blocks
// ---------------------------------------------------------------------------

function OpportunityBody({ opportunity }: { opportunity: Opportunity }) {
  return (
    <div className="flex flex-col gap-6">
      <HeaderBlock opportunity={opportunity} />
      <Separator />
      <ScoreBlock scores={opportunity.scores} />
      <Separator />
      <SnapshotBlock snapshot={opportunity.snapshot} />
      <Separator />
      <ReasoningBlock reasoning={opportunity.reasoning} />
      <Separator />
      <HeadlinesBlock snapshot={opportunity.snapshot} />
    </div>
  )
}

function HeaderBlock({ opportunity }: { opportunity: Opportunity }) {
  return (
    <section className="flex flex-col gap-3">
      <div className="flex flex-wrap items-center gap-2">
        <Badge
          variant="outline"
          className={cn(
            "text-[10px]",
            DECISION_TONE[opportunity.decision]
          )}
        >
          {DECISION_LABEL[opportunity.decision]}
        </Badge>
        <span className="font-mono text-xs text-muted-foreground">
          rank #{opportunity.rank}
        </span>
        {opportunity.sector && (
          <Badge variant="outline" className="text-[10px]">
            {opportunity.sector}
          </Badge>
        )}
      </div>
      <div className="grid grid-cols-3 gap-3">
        <StatBlock
          label="Opportunity score"
          value={opportunity.opportunity_score.toFixed(2)}
        />
        <StatBlock
          label="Decision confidence"
          value={`${(opportunity.confidence * 100).toFixed(0)}%`}
        />
        <StatBlock
          label="5D forecast"
          value={
            opportunity.expected_return_proxy !== null
              ? `${(opportunity.expected_return_proxy * 100).toFixed(2)}%`
              : "—"
          }
        />
      </div>
      {opportunity.reasoning.headline && (
        <p className="text-sm leading-relaxed">
          {opportunity.reasoning.headline}
        </p>
      )}
    </section>
  )
}

function ScoreBlock({ scores }: { scores: ScoreBreakdown }) {
  const rows: Array<{ label: string; value: number }> = [
    { label: "Technical", value: scores.technical },
    { label: "Prediction", value: scores.prediction },
    { label: "Sentiment", value: scores.sentiment },
    { label: "Fundamental", value: scores.fundamental },
    { label: "News", value: scores.news },
    { label: "Risk", value: scores.risk },
  ]

  return (
    <section className="flex flex-col gap-3">
      <h3 className="text-xs uppercase tracking-wide text-muted-foreground">
        Score breakdown
      </h3>
      <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
        {rows.map((row) => (
          <ScoreBar key={row.label} label={row.label} value={row.value} />
        ))}
      </div>
      {(scores.freshness_penalty > 0 || scores.profile_adjustment !== 0) && (
        <p className="text-[10px] text-muted-foreground">
          Freshness penalty: {scores.freshness_penalty.toFixed(2)} · Profile
          adjustment: {scores.profile_adjustment.toFixed(2)}
        </p>
      )}
    </section>
  )
}

function ScoreBar({ label, value }: { label: string; value: number }) {
  // map [-1, 1] to a horizontal bar centered at 0.
  const clamped = Math.max(-1, Math.min(1, value))
  const widthPct = Math.min(100, Math.abs(clamped) * 100)
  const positive = clamped >= 0
  return (
    <div className="flex flex-col gap-1">
      <div className="flex items-center justify-between text-xs">
        <span>{label}</span>
        <span className="font-mono">{value.toFixed(2)}</span>
      </div>
      <div className="relative h-1.5 w-full rounded-full bg-muted">
        <div
          className={cn(
            "absolute top-0 h-1.5 rounded-full",
            positive ? "bg-emerald-500" : "bg-red-500"
          )}
          style={{
            width: `${widthPct / 2}%`,
            left: positive ? "50%" : `${50 - widthPct / 2}%`,
          }}
        />
        <div className="absolute top-0 h-1.5 w-px bg-border left-1/2" />
      </div>
    </div>
  )
}

function SnapshotBlock({ snapshot }: { snapshot: TickerSnapshot }) {
  return (
    <section className="flex flex-col gap-3">
      <h3 className="text-xs uppercase tracking-wide text-muted-foreground">
        Snapshot
      </h3>
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
        <SnapshotCell
          label="Price"
          value={formatCurrency(snapshot.current_price)}
        />
        <SnapshotCell
          label="20d return"
          value={formatPercent(snapshot.return_20d)}
        />
        <SnapshotCell
          label="60d return"
          value={formatPercent(snapshot.return_60d)}
        />
        <SnapshotCell
          label="RSI(14)"
          value={snapshot.rsi_14 !== null ? snapshot.rsi_14.toFixed(1) : "—"}
        />
        <SnapshotCell
          label="Volatility (ann.)"
          value={formatPercent(snapshot.volatility_annualized)}
        />
        <SnapshotCell
          label="Max drawdown"
          value={formatPercent(snapshot.max_drawdown)}
        />
        <SnapshotCell
          label="Sharpe"
          value={
            snapshot.sharpe_annualized !== null
              ? snapshot.sharpe_annualized.toFixed(2)
              : "—"
          }
        />
        <SnapshotCell
          label="Beta"
          value={snapshot.beta !== null ? snapshot.beta.toFixed(2) : "—"}
        />
        <SnapshotCell
          label="5D prediction"
          value={formatPercent(snapshot.predicted_return_5d)}
        />
        <SnapshotCell
          label="Sentiment"
          value={
            snapshot.sentiment_score !== null
              ? `${snapshot.sentiment_label ?? ""} (${snapshot.sentiment_score.toFixed(2)})`
              : "—"
          }
        />
        <SnapshotCell
          label="P/E"
          value={snapshot.pe_ratio !== null ? snapshot.pe_ratio.toFixed(1) : "—"}
        />
        <SnapshotCell
          label="EPS"
          value={snapshot.eps !== null ? snapshot.eps.toFixed(2) : "—"}
        />
      </div>
      <p className="text-[10px] text-muted-foreground">
        Coverage: {snapshot.data_coverage_days} days
        {snapshot.freshness_days !== null &&
          ` · as of ${snapshot.as_of ?? "—"} (${snapshot.freshness_days}d old)`}
      </p>
    </section>
  )
}

function SnapshotCell({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex flex-col gap-0.5 rounded-md border border-border p-2">
      <span className="text-[10px] text-muted-foreground">{label}</span>
      <span className="font-mono text-sm">{value}</span>
    </div>
  )
}

function ReasoningBlock({ reasoning }: { reasoning: OpportunityReasoning }) {
  const sections: Array<{ label: string; text: string | null }> = [
    { label: "Overview", text: reasoning.overview },
    { label: "Technical thesis", text: reasoning.technical_thesis },
    { label: "Fundamental thesis", text: reasoning.fundamental_thesis },
    { label: "Prediction signal", text: reasoning.prediction_signal },
    { label: "Sentiment & news context", text: reasoning.sentiment_context },
    { label: "Risk caveats", text: reasoning.risk_caveats },
    { label: "Why ranked here", text: reasoning.why_ranked_here },
    { label: "What would invalidate this", text: reasoning.invalidation },
  ]
  const visible = sections.filter((s) => s.text && s.text.length > 0)

  // when the shortlist reviewer ran we show prose under the "AI Reasoning"
  // label. when it did not, we still expose the deterministic drivers and
  // risks below — the title shifts to match so the user is not told to
  // expect narrative that isn't there.
  const hasAiProse = visible.length > 0
  const sectionTitle = hasAiProse ? "AI Reasoning" : "Deterministic rationale"

  return (
    <section className="flex flex-col gap-3">
      <h3 className="text-xs uppercase tracking-wide text-muted-foreground">
        {sectionTitle}
      </h3>

      {!hasAiProse && (
        <p className="text-sm text-muted-foreground italic">
          Shortlist reasoning unavailable for this run. Drivers and risks
          below are computed directly from the raw numbers in the snapshot.
        </p>
      )}

      {visible.map((section) => (
        <div key={section.label} className="flex flex-col gap-1">
          <span className="text-[10px] uppercase tracking-wide text-muted-foreground">
            {section.label}
          </span>
          <p className="text-sm leading-relaxed">{section.text}</p>
        </div>
      ))}

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
        <ReasoningList label="Drivers" items={reasoning.drivers} />
        <ReasoningList label="Risks" items={reasoning.risks} />
      </div>

      {reasoning.signals_used.length > 0 && (
        <div className="flex flex-wrap items-center gap-1.5">
          <span className="text-[10px] uppercase tracking-wide text-muted-foreground">
            Signals used
          </span>
          {reasoning.signals_used.map((signal) => (
            <Badge key={signal} variant="outline" className="text-[10px]">
              {signal}
            </Badge>
          ))}
        </div>
      )}
    </section>
  )
}

function ReasoningList({
  label,
  items,
}: {
  label: string
  items: string[]
}) {
  if (items.length === 0) {
    return (
      <div className="flex flex-col gap-1">
        <span className="text-[10px] uppercase tracking-wide text-muted-foreground">
          {label}
        </span>
        <span className="text-sm text-muted-foreground italic">None detected.</span>
      </div>
    )
  }
  return (
    <div className="flex flex-col gap-1">
      <span className="text-[10px] uppercase tracking-wide text-muted-foreground">
        {label}
      </span>
      <ul className="list-disc pl-4 text-sm text-foreground">
        {items.map((item) => (
          <li key={item}>{item}</li>
        ))}
      </ul>
    </div>
  )
}

function HeadlinesBlock({ snapshot }: { snapshot: TickerSnapshot }) {
  if (snapshot.headlines.length === 0) return null
  return (
    <section className="flex flex-col gap-3">
      <h3 className="text-xs uppercase tracking-wide text-muted-foreground">
        Recent headlines ({snapshot.news_count})
      </h3>
      <ul className="flex flex-col gap-2">
        {snapshot.headlines.map((item, idx) => (
          <li
            key={`${item.title}-${idx}`}
            className="flex flex-col gap-0.5 rounded-md border border-border p-2"
          >
            <span className="text-sm leading-snug">{item.title}</span>
            <div className="flex flex-wrap items-center gap-2 text-[10px] text-muted-foreground">
              {item.source && <span>{item.source}</span>}
              {item.published_at && (
                <span>
                  {new Date(item.published_at).toLocaleDateString()}
                </span>
              )}
              <Badge variant="outline" className="text-[10px]">
                {item.sentiment_label} ({item.sentiment_score.toFixed(2)})
              </Badge>
              {item.url && (
                <a
                  href={item.url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="underline hover:text-foreground"
                >
                  open
                </a>
              )}
            </div>
          </li>
        ))}
      </ul>
    </section>
  )
}

// ---------------------------------------------------------------------------
// scoped chat
// ---------------------------------------------------------------------------

const SUGGESTED_QUESTIONS = [
  "Why is this a buy candidate?",
  "What is the main risk here?",
  "What would invalidate this opportunity?",
  "Is this more technical or fundamental?",
]

function ScopedChat({ opportunityId }: { opportunityId: string }) {
  const [draft, setDraft] = React.useState("")
  const { data: history, isLoading } = useOpportunityQuestions(opportunityId)
  const { mutate: ask, isPending } = useAskOpportunityQuestion(opportunityId)
  const scrollerRef = React.useRef<HTMLDivElement>(null)

  // auto-scroll to the newest bubble when the chat grows. we keep it
  // simple: any time the list length changes, we jump to the bottom.
  React.useEffect(() => {
    const el = scrollerRef.current
    if (!el) return
    el.scrollTop = el.scrollHeight
  }, [history?.length, isPending])

  function handleSend(question: string) {
    const trimmed = question.trim()
    if (!trimmed) return
    ask(
      { question: trimmed },
      {
        onSuccess: () => {
          setDraft("")
        },
        onError: (err) => {
          // we never show a canned bubble. if the llm is offline the
          // server returns 503 and we surface it as a toast so the user
          // can retry when it is back up.
          toast.error(err.message || "could not send question")
        },
      }
    )
  }

  // the kit's ChatMessage speaks the AI SDK Message shape. we flatten
  // each db turn into a user bubble + an assistant bubble, so the ui
  // renders them with the right alignment and colors automatically.
  const turns = React.useMemo(() => toKitMessages(history), [history])

  return (
    <section className="flex flex-col gap-3">
      <h3 className="text-xs uppercase tracking-wide text-muted-foreground">
        Ask about this opportunity
      </h3>

      <p className="text-[10px] text-muted-foreground">
        The assistant only reads this opportunity&apos;s frozen snapshot and the
        other items in the same run. It cannot pull live data, rerun the
        screener, or analyze tickers outside the run.
      </p>

      {isLoading && <Skeleton className="h-20 w-full rounded-lg" />}

      {turns.length > 0 && (
        <div
          ref={scrollerRef}
          className="flex max-h-[28rem] flex-col gap-3 overflow-y-auto rounded-lg border border-border bg-muted/30 p-3"
        >
          {turns.map((msg) => (
            <ChatMessage
              key={msg.id}
              {...msg}
              animation="scale"
              showTimeStamp={Boolean(msg.createdAt)}
              actions={
                msg.role === "assistant" ? (
                  <CopyButton
                    content={msg.content}
                    copyMessage="Copied answer to clipboard"
                  />
                ) : undefined
              }
            />
          ))}
          {isPending && (
            <div className="flex items-center gap-2 pl-1">
              <TypingIndicator />
              <span className="text-[10px] uppercase tracking-wide text-muted-foreground">
                Scout is thinking…
              </span>
            </div>
          )}
        </div>
      )}

      {turns.length === 0 && isPending && (
        <div className="flex items-center gap-2">
          <TypingIndicator />
          <span className="text-[10px] uppercase tracking-wide text-muted-foreground">
            Scout is thinking…
          </span>
        </div>
      )}

      <div className="flex flex-col gap-2">
        <Textarea
          placeholder="Type a question about this opportunity…"
          rows={3}
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          onKeyDown={(e) => {
            // enter to send, shift+enter for newline. matches the kit.
            if (e.key === "Enter" && !e.shiftKey && !isPending) {
              e.preventDefault()
              handleSend(draft)
            }
          }}
        />
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap gap-1.5">
            {SUGGESTED_QUESTIONS.map((suggestion) => (
              <button
                key={suggestion}
                type="button"
                onClick={() => handleSend(suggestion)}
                disabled={isPending}
                className="rounded-full border border-border px-2.5 py-1 text-[10px] text-muted-foreground hover:bg-muted disabled:opacity-50"
              >
                {suggestion}
              </button>
            ))}
          </div>
          <Button
            size="sm"
            onClick={() => handleSend(draft)}
            disabled={isPending || !draft.trim()}
          >
            <Send className="size-3.5" />
            {isPending ? "Sending…" : "Ask"}
          </Button>
        </div>
      </div>
    </section>
  )
}

// flatten the persisted Q&A rows into the kit's Message[] format.
// one db row = two bubbles (user question + assistant answer).
function toKitMessages(
  history: OpportunityQuestion[] | undefined
): ChatKitMessage[] {
  if (!history) return []
  const out: ChatKitMessage[] = []
  for (const turn of history) {
    const createdAt = turn.created_at ? new Date(turn.created_at) : undefined
    out.push({
      id: `${turn.id}-q`,
      role: "user",
      content: turn.question,
      createdAt,
    })
    out.push({
      id: `${turn.id}-a`,
      role: "assistant",
      content: turn.answer,
      createdAt,
    })
  }
  return out
}

// ---------------------------------------------------------------------------
// formatting helpers
// ---------------------------------------------------------------------------

function StatBlock({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex flex-col gap-0.5 rounded-md border border-border p-3">
      <span className="text-[10px] text-muted-foreground">{label}</span>
      <span className="font-mono text-lg font-semibold">{value}</span>
    </div>
  )
}

function formatPercent(value: number | null | undefined): string {
  if (value === null || value === undefined) return "—"
  return `${(value * 100).toFixed(2)}%`
}

function formatCurrency(value: number | null | undefined): string {
  if (value === null || value === undefined) return "—"
  return `$${value.toLocaleString(undefined, {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })}`
}
