"use client"

import * as React from "react"
import { TrendingUp } from "lucide-react"
import { useAssetInfo, useCurrentPrice, useHistoricalPrices } from "@/hooks/use-market"
import { PageHeader } from "@/components/shared/page-header"
import { AssetSearch } from "@/components/market/asset-search"
import { AssetInfoCard } from "@/components/market/asset-info-card"
import { CurrentPriceCard } from "@/components/market/current-price-card"
import { PriceHistoryChart } from "@/components/market/price-history-chart"
import { EmptyState } from "@/components/shared/empty-state"
import { ErrorAlert } from "@/components/shared/error-alert"
import { Skeleton } from "@/components/ui/skeleton"

const INTERVALS = ["1d", "1w", "1m"] as const
export type CandleInterval = (typeof INTERVALS)[number]

export default function MarketPage() {
  const [selectedSymbol, setSelectedSymbol] = React.useState("")
  const [interval, setInterval] = React.useState<CandleInterval>("1d")

  const {
    data: assetInfo,
    isLoading: infoLoading,
    error: infoError,
  } = useAssetInfo(selectedSymbol)

  const {
    data: currentPrice,
    isLoading: priceLoading,
    error: priceError,
  } = useCurrentPrice(selectedSymbol)

  // always fetch 100 days, we aggregate on the frontend
  const {
    data: historicalPrices,
    isLoading: histLoading,
    error: histError,
  } = useHistoricalPrices(selectedSymbol, 100)

  const isLoading = infoLoading || priceLoading
  const anyError = infoError ?? priceError ?? histError

  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        title="Market"
        description="Search assets and explore real-time prices and history."
      />

      <AssetSearch onSelect={setSelectedSymbol} />

      {!selectedSymbol && (
        <EmptyState
          icon={TrendingUp}
          title="Search for an asset to get started"
          description="Enter a symbol or name above to view market data."
        />
      )}

      {selectedSymbol && anyError && (
        <ErrorAlert message={anyError.message} />
      )}

      {selectedSymbol && isLoading && (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <Skeleton className="h-40 w-full rounded-xl" />
          <Skeleton className="h-40 w-full rounded-xl" />
        </div>
      )}

      {selectedSymbol && !isLoading && assetInfo && currentPrice && (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <AssetInfoCard asset={assetInfo} />
          <CurrentPriceCard data={currentPrice} />
        </div>
      )}

      {selectedSymbol && assetInfo && (
        <div className="flex flex-col gap-3">
          {/* interval selector */}
          <div className="flex gap-0.5 self-start rounded-lg bg-muted p-0.5">
            {INTERVALS.map((iv) => (
              <button
                key={iv}
                onClick={() => setInterval(iv)}
                className={`rounded-md px-2.5 py-1 text-[11px] font-mono font-medium uppercase transition-colors ${
                  interval === iv
                    ? "bg-background text-foreground shadow-sm"
                    : "text-muted-foreground hover:text-foreground"
                }`}
              >
                {iv}
              </button>
            ))}
          </div>

          {histLoading && (
            <Skeleton className="h-[28rem] w-full rounded-xl" />
          )}

          {histError && !histLoading && (
            <ErrorAlert message={histError.message} />
          )}

          {historicalPrices && !histLoading && (
            <PriceHistoryChart data={historicalPrices} interval={interval} />
          )}
        </div>
      )}
    </div>
  )
}
