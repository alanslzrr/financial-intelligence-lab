import { format } from "date-fns"
import type { CurrentPriceResponse } from "@/types"
import {
  Card,
  CardHeader,
  CardTitle,
  CardContent,
} from "@/components/ui/card"

interface CurrentPriceCardProps {
  data: CurrentPriceResponse
}

export function CurrentPriceCard({ data }: CurrentPriceCardProps) {
  const formattedTimestamp = (() => {
    try {
      return format(new Date(data.timestamp), "MMM d, yyyy HH:mm:ss")
    } catch {
      return data.timestamp
    }
  })()

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-sm font-medium text-muted-foreground">
          Current Price
        </CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-2">
        <div className="flex items-baseline gap-2">
          <span className="font-mono text-3xl font-bold tracking-tight">
            {Number(data.price).toLocaleString(undefined, {
              minimumFractionDigits: 2,
              maximumFractionDigits: 6,
            })}
          </span>
          <span className="text-sm text-muted-foreground font-medium">
            {data.currency}
          </span>
        </div>
        <p className="text-xs text-muted-foreground font-mono">
          {formattedTimestamp}
        </p>
      </CardContent>
    </Card>
  )
}
