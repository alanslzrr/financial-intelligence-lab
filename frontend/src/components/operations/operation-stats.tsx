"use client"

import type { OperationStats } from "@/types"
import { StatCard } from "@/components/shared/stat-card"
import { formatCurrency, formatNumber } from "@/lib/formatters"

interface OperationStatsProps {
  stats: OperationStats
}

export function OperationStatsDisplay({ stats }: OperationStatsProps) {
  return (
    <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-6">
      <StatCard
        label="Total Operations"
        value={String(stats.total_operations)}
      />
      <StatCard
        label="Buy Orders"
        value={String(stats.total_buys)}
      />
      <StatCard
        label="Sell Orders"
        value={String(stats.total_sells)}
      />
      <StatCard
        label="Total Invested"
        value={formatCurrency(stats.total_invested)}
      />
      <StatCard
        label="Total Withdrawn"
        value={formatCurrency(stats.total_withdrawn)}
      />
      <StatCard
        label="Unique Assets"
        value={String(stats.unique_assets)}
        description={`Total fees: ${formatCurrency(stats.total_fees)}`}
      />
    </div>
  )
}
