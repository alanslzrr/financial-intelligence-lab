"use client"

import { Newspaper, PlugZap } from "lucide-react"

import { usePortfolioNewsRadar } from "@/hooks/use-portfolio-news-radar"
import { ErrorAlert } from "@/components/shared/error-alert"
import { EmptyState } from "@/components/shared/empty-state"
import { Skeleton } from "@/components/ui/skeleton"
import { NewsRadarSummary } from "./news-radar-summary"
import { NewsRadarList } from "./news-radar-list"

interface NewsRadarSectionProps {
  portfolioId: string
  baseCurrency?: string
}

function NewsRadarSkeleton() {
  return (
    <div className="flex flex-col gap-4">
      <Skeleton className="h-32 w-full rounded-xl" />
      <div className="grid grid-cols-1 gap-3 lg:grid-cols-2">
        {Array.from({ length: 4 }).map((_, i) => (
          <Skeleton key={i} className="h-36 w-full rounded-xl" />
        ))}
      </div>
    </div>
  )
}

export function NewsRadarSection({
  portfolioId,
  baseCurrency,
}: NewsRadarSectionProps) {
  const { data, isLoading, error } = usePortfolioNewsRadar(portfolioId)

  return (
    <section className="flex flex-col gap-4">
      <div className="flex flex-col gap-1">
        <h2 className="text-lg font-semibold text-foreground">News Radar</h2>
        <p className="text-xs text-muted-foreground">
          Live news ranked by exposure to your portfolio. Direct ticker hits
          first, then sector context from peers you don&apos;t hold.
        </p>
      </div>

      {isLoading && <NewsRadarSkeleton />}

      {error && !isLoading && (
        <ErrorAlert
          message={
            error instanceof Error
              ? error.message
              : "Could not load the portfolio news radar."
          }
        />
      )}

      {data && !isLoading && !error && (
        <div className="flex flex-col gap-6">
          <NewsRadarSummary
            summary={data.summary}
            asOf={data.as_of}
            sourceStatus={data.source_status}
            notes={data.notes}
            pricesStaleDays={data.prices_stale_days}
            baseCurrency={baseCurrency}
          />

          {/* Keep "source unavailable" separate from "no news" so this state
              never implies the feed worked and simply found nothing. */}
          {data.source_status === "unavailable" &&
          data.top_alerts.length === 0 ? (
            <EmptyState
              icon={PlugZap}
              title="Live news source is unavailable"
              description="The news provider is not configured or rejected every request. Sentiment scoring still works once the source is restored."
            />
          ) : data.top_alerts.length === 0 &&
            data.direct_ticker_news.length === 0 &&
            data.sector_news.length === 0 ? (
            <EmptyState
              icon={Newspaper}
              title="No news for this portfolio yet"
              description="We'll keep watching. Come back in a few minutes or refresh to retry."
            />
          ) : (
            <>
              {data.top_alerts.length > 0 && (
                <NewsRadarList
                  title="Top alerts"
                  description="Highest relevance for your current positions"
                  items={data.top_alerts}
                  limit={5}
                />
              )}

              <NewsRadarList
                title="Direct ticker news"
                description="News on the tickers you actually hold"
                items={data.direct_ticker_news}
                emptyMessage="No direct ticker news in the last 7 days."
              />

              <NewsRadarList
                title="Sector news"
                description="News from peer tickers in the same sectors as your holdings"
                items={data.sector_news}
                emptyMessage="No sector peer news available."
              />
            </>
          )}
        </div>
      )}
    </section>
  )
}
