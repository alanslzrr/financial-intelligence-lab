"use client"

import * as React from "react"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { Badge } from "@/components/ui/badge"
import { ActionsTable } from "@/components/rebalancing/actions-table"
import { ExecutiveSummary } from "./executive-summary"
import { FinalReportCard } from "./final-report-card"
import { TimingTab } from "./timing-tab"
import { BiasGateTab } from "./bias-gate-tab"
import { DevilsAdvocateTab } from "./devils-advocate-tab"
import { TickerDrawer } from "./ticker-drawer"
import type { DecisionExplainResponse } from "@/types"

interface ExplainedPlanProps {
  data: DecisionExplainResponse
}

export function ExplainedPlan({ data }: ExplainedPlanProps) {
  const [selectedTicker, setSelectedTicker] = React.useState<string | null>(null)

  // when a new explain response lands (new portfolio_id or re-run), drop any
  // open drawer selection — the ticker from the previous plan may not even
  // exist in the new one.
  React.useEffect(() => {
    setSelectedTicker(null)
  }, [data.portfolio_id, data.timing, data.bias_gate, data.devils_advocate])

  const guardrailCount = data.timing.decisions.filter(
    (d) => d.guardrail_triggered
  ).length
  const biasCount = data.bias_gate.flags.length
  const challengeCount = data.devils_advocate.challenges.length

  return (
    <div className="flex flex-col gap-4">
      <ExecutiveSummary data={data} />

      <ActionsTable data={data.rebalancing} onRowClick={setSelectedTicker} />

      <Tabs defaultValue="final-report">
        <TabsList>
          <TabsTrigger value="final-report">Final report</TabsTrigger>
          <TabsTrigger value="timing">
            <span className="flex items-center gap-1.5">
              Timing
              {guardrailCount > 0 && (
                <Badge
                  variant="outline"
                  className="h-4 px-1 text-[10px] bg-amber-500/10 text-amber-600 border-amber-500/20"
                >
                  {guardrailCount}
                </Badge>
              )}
            </span>
          </TabsTrigger>
          <TabsTrigger value="bias-gate">
            <span className="flex items-center gap-1.5">
              Bias gate
              {biasCount > 0 && (
                <Badge variant="outline" className="h-4 px-1 text-[10px]">
                  {biasCount}
                </Badge>
              )}
            </span>
          </TabsTrigger>
          <TabsTrigger value="devils-advocate">
            <span className="flex items-center gap-1.5">
              Devil&apos;s advocate
              {challengeCount > 0 && (
                <Badge
                  variant="outline"
                  className="h-4 px-1 text-[10px] bg-amber-500/10 text-amber-600 border-amber-500/20"
                >
                  {challengeCount}
                </Badge>
              )}
            </span>
          </TabsTrigger>
        </TabsList>

        <TabsContent value="final-report">
          <FinalReportCard report={data.final_report} />
        </TabsContent>

        <TabsContent value="timing">
          <TimingTab timing={data.timing} onSelectTicker={setSelectedTicker} />
        </TabsContent>

        <TabsContent value="bias-gate">
          <BiasGateTab bias={data.bias_gate} onSelectTicker={setSelectedTicker} />
        </TabsContent>

        <TabsContent value="devils-advocate">
          <DevilsAdvocateTab
            devils={data.devils_advocate}
            onSelectTicker={setSelectedTicker}
          />
        </TabsContent>
      </Tabs>

      <TickerDrawer
        ticker={selectedTicker}
        decision={data}
        actions={data.rebalancing.actions}
        onClose={() => setSelectedTicker(null)}
      />
    </div>
  )
}
