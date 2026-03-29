"use client"

import type { PortfolioResponse } from "@/types"
import {
  Card,
  CardHeader,
  CardTitle,
  CardDescription,
  CardContent,
  CardFooter,
} from "@/components/ui/card"
import { Button } from "@/components/ui/button"
import { formatCurrency, formatPercentage } from "@/lib/formatters"

interface PortfolioCardProps {
  portfolio: PortfolioResponse
  onView: () => void
  onDelete: () => void
}

export function PortfolioCard({
  portfolio,
  onView,
  onDelete,
}: PortfolioCardProps) {
  const gainLoss = parseFloat(portfolio.total_gain_loss)
  const gainLossSign = gainLoss >= 0 ? "+" : ""

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-base">{portfolio.name}</CardTitle>
        {portfolio.description && (
          <CardDescription className="line-clamp-2">
            {portfolio.description}
          </CardDescription>
        )}
      </CardHeader>

      <CardContent>
        <div className="grid grid-cols-2 gap-3">
          <div className="flex flex-col gap-0.5">
            <p className="text-xs text-muted-foreground">Value</p>
            <p className="font-mono text-sm font-medium tabular-nums">
              {formatCurrency(portfolio.total_value, portfolio.base_currency)}
            </p>
          </div>
          <div className="flex flex-col gap-0.5">
            <p className="text-xs text-muted-foreground">Cost</p>
            <p className="font-mono text-sm font-medium tabular-nums">
              {formatCurrency(portfolio.total_cost, portfolio.base_currency)}
            </p>
          </div>
          <div className="flex flex-col gap-0.5">
            <p className="text-xs text-muted-foreground">Gain / Loss</p>
            <p className="font-mono text-sm font-medium tabular-nums">
              {gainLossSign}
              {formatCurrency(
                portfolio.total_gain_loss,
                portfolio.base_currency
              )}
            </p>
          </div>
          <div className="flex flex-col gap-0.5">
            <p className="text-xs text-muted-foreground">Return</p>
            <p className="font-mono text-sm font-medium tabular-nums">
              {formatPercentage(portfolio.total_gain_loss_percent)}
            </p>
          </div>
        </div>
      </CardContent>

      <CardFooter className="flex gap-2">
        <Button variant="outline" size="sm" onClick={onView} className="flex-1">
          View
        </Button>
        <Button
          variant="outline"
          size="sm"
          onClick={onDelete}
          className="flex-1 text-destructive hover:text-destructive"
        >
          Delete
        </Button>
      </CardFooter>
    </Card>
  )
}
