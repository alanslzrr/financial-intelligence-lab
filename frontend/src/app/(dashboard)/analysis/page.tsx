"use client"

import * as React from "react"
import { toast } from "sonner"

import { ErrorAlert } from "@/components/shared/error-alert"
import { PageHeader } from "@/components/shared/page-header"
import { Skeleton } from "@/components/ui/skeleton"

import { OpportunitiesTable } from "@/components/opportunity/opportunities-table"
import { OpportunityDrawer } from "@/components/opportunity/opportunity-drawer"
import { RunSummary } from "@/components/opportunity/run-summary"
import { SetupPanel } from "@/components/opportunity/setup-panel"

import {
  useRunOpportunityScout,
  useUniverseMeta,
} from "@/hooks/use-opportunity-scout"
import { usePortfolios } from "@/hooks/use-portfolios"
import type { ScoutRequest, ScoutRun } from "@/types"

// this page replaces the old AI Analysis tabs. the route is kept so any
// saved bookmarks still work; the url /analysis now serves the scout.
export default function OpportunityScoutPage() {
  const [selectedOpportunityId, setSelectedOpportunityId] =
    React.useState<string | null>(null)

  // we hold the visible run in local state (instead of reading scout.data)
  // so that a failed request cannot resurface the previous success. the
  // mutation cache is opaque to us; only a successful run should feed ui.
  const [run, setRun] = React.useState<ScoutRun | null>(null)

  const meta = useUniverseMeta()
  const portfolios = usePortfolios()
  const scout = useRunOpportunityScout()

  function handleRun(payload: ScoutRequest) {
    setSelectedOpportunityId(null)
    setRun(null)  // clear stale result before the new request is in flight
    scout.mutate(payload, {
      onSuccess: (nextRun) => {
        setRun(nextRun)
        if (nextRun.opportunities.length === 0) {
          toast.info("No opportunities cleared the bar for this run.")
        } else {
          toast.success(
            `Found ${nextRun.opportunities.length} opportunity(ies) across ${nextRun.summary.evaluated_count} ticker(s).`
          )
        }
      },
      onError: (err) => {
        toast.error(err.message || "opportunity scout failed")
      },
    })
  }

  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        title="Opportunity Scout"
        description="A screener for this universe and risk profile. Deterministic scoring first, AI reasoning on the shortlist."
      />

      <SetupPanel
        meta={meta.data}
        metaLoading={meta.isLoading}
        portfolios={portfolios.data ?? []}
        portfoliosLoading={portfolios.isLoading}
        isRunning={scout.isPending}
        onRun={handleRun}
      />

      {scout.error && <ErrorAlert message={scout.error.message} />}

      {scout.isPending && (
        <div className="flex flex-col gap-3">
          <Skeleton className="h-28 w-full rounded-xl" />
          <Skeleton className="h-64 w-full rounded-xl" />
        </div>
      )}

      {!scout.isPending && run && (
        <>
          <RunSummary summary={run.summary} createdAt={run.created_at} />
          <OpportunitiesTable
            opportunities={run.opportunities}
            onSelect={setSelectedOpportunityId}
            selectedId={selectedOpportunityId}
          />
        </>
      )}

      <OpportunityDrawer
        opportunityId={selectedOpportunityId}
        onClose={() => setSelectedOpportunityId(null)}
      />

      <p className="text-xs text-muted-foreground">
        Scores and decisions are generated from historical data and AI
        reasoning. They are informational and do not constitute investment
        advice.
      </p>
    </div>
  )
}
