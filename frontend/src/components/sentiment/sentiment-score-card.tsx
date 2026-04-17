import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"
import type { SentimentResponse } from "@/types"

interface SentimentScoreCardProps {
  data: SentimentResponse
}

const SOURCE_LABELS: Record<SentimentResponse["data_source"], string> = {
  finnhub_live: "Finnhub live",
  local_json: "Local news cache",
  parquet_cache: "Notebook cache",
  empty: "No source",
}

export function SentimentScoreCard({ data }: SentimentScoreCardProps) {
  return (
    <Card>
      <CardHeader className="pb-2">
        <CardTitle className="text-sm font-medium text-muted-foreground">
          Sentiment Analysis
        </CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-3">
        <div className="flex items-end gap-3">
          <span className="text-5xl font-bold font-mono tracking-tight">
            {data.overall_score.toFixed(2)}
          </span>
          <div className="mb-1 flex flex-col gap-1">
            <Badge variant="secondary">{data.overall_label}</Badge>
            <Badge variant="outline" className="text-[10px]">
              {SOURCE_LABELS[data.data_source]}
            </Badge>
            <span className="text-xs text-muted-foreground font-mono">
              {data.symbol}
            </span>
          </div>
        </div>
        <p className="text-xs text-muted-foreground">
          Based on{" "}
          <span className="font-mono font-medium text-foreground">
            {data.news_count}
          </span>{" "}
          news articles
        </p>
        {data.as_of_date && (
          <p className="text-xs text-muted-foreground">
            Latest item:{" "}
            <span className="font-mono text-foreground">
              {new Date(data.as_of_date).toLocaleDateString()}
            </span>
          </p>
        )}
      </CardContent>
    </Card>
  )
}
