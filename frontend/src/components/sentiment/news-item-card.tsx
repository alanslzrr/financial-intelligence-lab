import { Card, CardContent } from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"
import type { NewsItem } from "@/types"

interface NewsItemCardProps {
  item: NewsItem
}

function formatDate(dateStr: string): string {
  try {
    return new Date(dateStr).toLocaleDateString(undefined, {
      year: "numeric",
      month: "short",
      day: "numeric",
    })
  } catch {
    return dateStr
  }
}

export function NewsItemCard({ item }: NewsItemCardProps) {
  return (
    <Card>
      <CardContent className="p-4">
        <div className="flex flex-col gap-2">
          <div className="flex items-start justify-between gap-3">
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
            {item.sentiment_label && (
              <Badge variant="outline" className="shrink-0">
                {item.sentiment_label}
              </Badge>
            )}
          </div>

          <div className="flex items-center justify-between gap-2">
            <p className="text-xs text-muted-foreground">
              {item.source}
              {item.published_at && (
                <> &middot; {formatDate(item.published_at)}</>
              )}
            </p>
            {item.sentiment_score !== null && (
              <span className="text-xs font-mono text-muted-foreground">
                {item.sentiment_score.toFixed(3)}
              </span>
            )}
          </div>
        </div>
      </CardContent>
    </Card>
  )
}
