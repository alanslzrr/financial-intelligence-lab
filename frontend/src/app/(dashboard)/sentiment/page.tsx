"use client"

import * as React from "react"
import { toast } from "sonner"
import { Search } from "lucide-react"
import { ApiError } from "@/lib/api-client"
import { useSentiment } from "@/hooks/use-sentiment"
import { PageHeader } from "@/components/shared/page-header"
import { EmptyState } from "@/components/shared/empty-state"
import { ErrorAlert } from "@/components/shared/error-alert"
import { SentimentScoreCard } from "@/components/sentiment/sentiment-score-card"
import { NewsItemCard } from "@/components/sentiment/news-item-card"
import { Input } from "@/components/ui/input"
import { Button } from "@/components/ui/button"
import { Label } from "@/components/ui/label"
import { Card, CardContent } from "@/components/ui/card"
import { Skeleton } from "@/components/ui/skeleton"

export default function SentimentPage() {
  const [symbol, setSymbol] = React.useState("")
  const [isUnderDevelopment, setIsUnderDevelopment] = React.useState(false)

  const { mutate: fetchSentiment, data, isPending, error, reset } = useSentiment()

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    const trimmed = symbol.trim().toUpperCase()
    if (!trimmed) return

    reset()
    setIsUnderDevelopment(false)

    fetchSentiment(trimmed, {
      onSuccess: () => {
        toast.success(`Sentiment loaded for ${trimmed}`)
      },
      onError: (err) => {
        if (err instanceof ApiError && err.statusCode === 501) {
          setIsUnderDevelopment(true)
        } else {
          toast.error(err.message)
        }
      },
    })
  }

  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        title="Sentiment Analysis"
        description="Analyze market sentiment for any asset based on recent news."
      />

      <form onSubmit={handleSubmit} className="flex flex-col gap-3">
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="sentiment-symbol">Asset Symbol</Label>
          <div className="flex items-center gap-2">
            <Input
              id="sentiment-symbol"
              placeholder="e.g. AAPL, BTC-USD"
              value={symbol}
              onChange={(e) => setSymbol(e.target.value)}
              className="max-w-xs font-mono"
              autoComplete="off"
            />
            <Button type="submit" disabled={isPending || !symbol.trim()}>
              {isPending ? "Analyzing…" : "Analyze"}
            </Button>
          </div>
        </div>
      </form>

      {isUnderDevelopment && (
        <Card>
          <CardContent className="p-4">
            <p className="text-sm text-muted-foreground">
              This feature is under development. Sentiment analysis will be
              available in a future release.
            </p>
          </CardContent>
        </Card>
      )}

      {error && !isUnderDevelopment && <ErrorAlert message={error.message} />}

      {isPending && (
        <div className="flex flex-col gap-3">
          <Skeleton className="h-32 w-full rounded-xl" />
          {Array.from({ length: 3 }).map((_, i) => (
            <Skeleton key={i} className="h-20 w-full rounded-lg" />
          ))}
        </div>
      )}

      {data && !isPending && (
        <div className="flex flex-col gap-4">
          <SentimentScoreCard data={data} />

          {data.items.length === 0 ? (
            <EmptyState
              icon={Search}
              title="No news found"
              description="No news articles were found for this symbol."
            />
          ) : (
            <div className="flex flex-col gap-2">
              <h3 className="text-sm font-medium text-muted-foreground">
                News Articles ({data.items.length})
              </h3>
              {data.items.map((item, i) => (
                <NewsItemCard key={i} item={item} />
              ))}
            </div>
          )}
        </div>
      )}

      {!data && !isPending && !error && !isUnderDevelopment && (
        <EmptyState
          icon={Search}
          title="Enter a symbol to analyze sentiment"
          description="Type an asset symbol above and click Analyze to see market sentiment."
        />
      )}
    </div>
  )
}
