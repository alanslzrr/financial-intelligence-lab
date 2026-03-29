import type { AssetInfo } from "@/types"
import {
  Card,
  CardHeader,
  CardTitle,
  CardContent,
} from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"

interface AssetInfoCardProps {
  asset: AssetInfo
}

export function AssetInfoCard({ asset }: AssetInfoCardProps) {
  return (
    <Card>
      <CardHeader>
        <div className="flex items-start justify-between gap-3">
          <div className="flex flex-col gap-1">
            <span className="font-mono text-2xl font-bold tracking-tight">
              {asset.symbol}
            </span>
            <CardTitle className="text-base text-muted-foreground font-normal">
              {asset.name}
            </CardTitle>
          </div>
          <Badge variant="secondary" className="shrink-0 mt-1">
            {asset.asset_type}
          </Badge>
        </div>
      </CardHeader>
      <CardContent className="flex flex-col gap-3">
        <div className="grid grid-cols-2 gap-x-4 gap-y-2 text-sm">
          <div className="flex flex-col gap-0.5">
            <span className="text-xs text-muted-foreground uppercase tracking-wide">
              Currency
            </span>
            <span className="font-mono font-medium">{asset.currency}</span>
          </div>
          {asset.exchange && (
            <div className="flex flex-col gap-0.5">
              <span className="text-xs text-muted-foreground uppercase tracking-wide">
                Exchange
              </span>
              <span className="font-medium">{asset.exchange}</span>
            </div>
          )}
        </div>
        {asset.description && (
          <p className="text-sm text-muted-foreground leading-relaxed">
            {asset.description}
          </p>
        )}
      </CardContent>
    </Card>
  )
}
