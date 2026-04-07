"use client"

import { NewsRadarAlertCard } from "./news-radar-alert-card"
import { EmptyState } from "@/components/shared/empty-state"
import { Newspaper } from "lucide-react"
import type { NewsRadarItem } from "@/types"

interface NewsRadarListProps {
  title: string
  description?: string
  items: NewsRadarItem[]
  emptyMessage?: string
  limit?: number
}

export function NewsRadarList({
  title,
  description,
  items,
  emptyMessage = "No news found yet.",
  limit = 6,
}: NewsRadarListProps) {
  const visible = items.slice(0, limit)

  return (
    <section className="flex flex-col gap-3">
      <div className="flex flex-col gap-0.5">
        <h3 className="text-sm font-semibold text-foreground">{title}</h3>
        {description && (
          <p className="text-xs text-muted-foreground">{description}</p>
        )}
      </div>

      {visible.length === 0 ? (
        <EmptyState icon={Newspaper} title={emptyMessage} />
      ) : (
        <div className="grid grid-cols-1 gap-3 lg:grid-cols-2">
          {visible.map((item, idx) => (
            <NewsRadarAlertCard key={`${item.url || item.headline}-${idx}`} item={item} />
          ))}
        </div>
      )}
    </section>
  )
}
