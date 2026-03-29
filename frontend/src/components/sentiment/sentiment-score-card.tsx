import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"
import type { SentimentResponse } from "@/types"

interface SentimentScoreCardProps {
  data: SentimentResponse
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
      </CardContent>
    </Card>
  )
}
