"use client"

import * as React from "react"
import { useParams, useRouter } from "next/navigation"
import { ArrowLeftIcon } from "lucide-react"

import { usePortfolio } from "@/hooks/use-portfolios"
import { AllocationPieChart } from "@/components/portfolios/allocation-pie-chart"
import { PositionsTable } from "@/components/portfolios/positions-table"
import { NewsRadarSection } from "@/components/portfolios/news-radar/news-radar-section"
import { PageHeader } from "@/components/shared/page-header"
import { StatCard } from "@/components/shared/stat-card"
import { ErrorAlert } from "@/components/shared/error-alert"
import { Button } from "@/components/ui/button"
import { Skeleton } from "@/components/ui/skeleton"
import { formatCurrency, formatPercentage } from "@/lib/formatters"

function DetailSkeleton() {
  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-col gap-2">
        <Skeleton className="h-6 w-48" />
        <Skeleton className="h-4 w-32" />
      </div>
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        {Array.from({ length: 4 }).map((_, i) => (
          <Skeleton key={i} className="h-24 w-full rounded-xl" />
        ))}
      </div>
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <Skeleton className="h-80 w-full rounded-xl" />
        <Skeleton className="h-80 w-full rounded-xl" />
      </div>
    </div>
  )
}

export default function PortfolioDetailPage() {
  const params = useParams()
  const router = useRouter()
  const portfolioId = params.portfolioId as string

  const { data: portfolio, isLoading, error } = usePortfolio(portfolioId)

  if (isLoading) {
    return <DetailSkeleton />
  }

  if (error || !portfolio) {
    return (
      <div className="flex flex-col gap-6">
        <Button
          variant="ghost"
          size="sm"
          onClick={() => router.push("/portfolios")}
          className="w-fit"
        >
          <ArrowLeftIcon data-icon="inline-start" />
          Back to Portfolios
        </Button>
        <ErrorAlert
          message={
            error instanceof Error
              ? error.message
              : "Portfolio not found."
          }
        />
      </div>
    )
  }

  const gainLossSign = parseFloat(portfolio.total_gain_loss) >= 0 ? "+" : ""

  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        title={portfolio.name}
        description={portfolio.description ?? undefined}
      >
        <Button
          variant="outline"
          size="sm"
          onClick={() => router.push("/portfolios")}
        >
          <ArrowLeftIcon data-icon="inline-start" />
          Back
        </Button>
      </PageHeader>

      {/* Stat cards */}
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <StatCard
          label="Total Value"
          value={formatCurrency(portfolio.total_value, portfolio.base_currency)}
        />
        <StatCard
          label="Total Cost"
          value={formatCurrency(portfolio.total_cost, portfolio.base_currency)}
        />
        <StatCard
          label="Gain / Loss"
          value={`${gainLossSign}${formatCurrency(
            portfolio.total_gain_loss,
            portfolio.base_currency
          )}`}
        />
        <StatCard
          label="Return"
          value={formatPercentage(portfolio.total_gain_loss_percent)}
        />
      </div>

      {/* Charts and table */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <AllocationPieChart assets={portfolio.assets} />
        <PositionsTable assets={portfolio.assets} />
      </div>

      {/* News Radar */}
      {/* I pass the portfolio currency down so the radar can format the stored
          portfolio value consistently even if the live news feed is degraded. */}
      <NewsRadarSection
        portfolioId={portfolioId}
        baseCurrency={portfolio.base_currency}
      />
    </div>
  )
}
