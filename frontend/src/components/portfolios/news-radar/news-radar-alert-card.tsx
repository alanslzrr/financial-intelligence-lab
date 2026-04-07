"use client"

import { Card, CardContent } from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"
import { formatPercentage, formatRelativeTime } from "@/lib/formatters"
import type { NewsRadarItem } from "@/types"

interface NewsRadarAlertCardProps {
  item: NewsRadarItem
}

function tagVariant(tag: string): "default" | "secondary" | "destructive" | "outline" {
  if (tag === "Direct") return "default"
  if (tag === "Negative sentiment") return "destructive"
  if (tag === "High exposure") return "secondary"
  return "outline"
}

function sentimentVariant(label: string): "secondary" | "destructive" | "outline" {
  if (label === "negative") return "destructive"
  if (label === "positive") return "secondary"
  return "outline"
}

export function NewsRadarAlertCard({ item }: NewsRadarAlertCardProps) {
  return (
    <Card>
      <CardContent className="flex flex-col gap-3 p-4">
        <div className="flex flex-wrap items-center gap-1.5">
          {item.tags.map((tag) => (
            <Badge key={tag} variant={tagVariant(tag)}>
              {tag}
            </Badge>
          ))}
          <Badge variant={sentimentVariant(item.sentiment_label)}>
            {item.sentiment_label}
          </Badge>
        </div>

        {item.url ? (
          <a
            href={item.url}
            target="_blank"
            rel="noopener noreferrer"
            className="text-sm font-medium leading-snug hover:underline"
          >
            {item.headline}
          </a>
        ) : (
          <p className="text-sm font-medium leading-snug">{item.headline}</p>
        )}

        <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-muted-foreground">
          {item.ticker && (
            <span className="font-mono font-medium text-foreground">
              {item.ticker}
            </span>
          )}
          {item.sector && <span>{item.sector}</span>}
          <span>{item.source}</span>
          <span>&middot;</span>
          <span>{formatRelativeTime(item.published_at)}</span>
        </div>

        <div className="flex items-center justify-between text-xs text-muted-foreground">
          <span>
            Exposure:{" "}
            <span className="font-mono text-foreground">
              {formatPercentage(item.exposure_weight)}
            </span>
          </span>
          <span>
            Relevance:{" "}
            <span className="font-mono text-foreground">
              {(item.relevance_score * 100).toFixed(0)}
            </span>
          </span>
        </div>
      </CardContent>
    </Card>
  )
}
