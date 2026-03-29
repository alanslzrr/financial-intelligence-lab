"use client"

import { LayoutList } from "lucide-react"

import type { PortfolioAsset } from "@/types"
import { EmptyState } from "@/components/shared/empty-state"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import { formatCurrency, formatNumber, formatPercentage } from "@/lib/formatters"

interface PositionsTableProps {
  assets: PortfolioAsset[]
}

export function PositionsTable({ assets }: PositionsTableProps) {
  if (!assets || assets.length === 0) {
    return (
      <Card>
        <CardHeader>
          <CardTitle className="text-sm font-medium">Positions</CardTitle>
        </CardHeader>
        <CardContent>
          <EmptyState
            icon={LayoutList}
            title="No positions"
            description="Record buy operations to see your holdings here."
          />
        </CardContent>
      </Card>
    )
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-sm font-medium">Positions</CardTitle>
      </CardHeader>
      <CardContent className="p-0">
        <div className="overflow-x-auto">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Symbol</TableHead>
                <TableHead className="text-right">Quantity</TableHead>
                <TableHead className="text-right">Avg Price</TableHead>
                <TableHead className="text-right">Current Price</TableHead>
                <TableHead className="text-right">Value</TableHead>
                <TableHead className="text-right">G/L</TableHead>
                <TableHead className="text-right">G/L %</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {assets.map((asset) => {
                const gainLoss = parseFloat(asset.gain_loss)
                const gainLossSign = gainLoss >= 0 ? "+" : ""

                return (
                  <TableRow key={asset.id}>
                    <TableCell className="font-medium">
                      {asset.asset_symbol}
                    </TableCell>
                    <TableCell className="text-right font-mono tabular-nums">
                      {formatNumber(asset.quantity, 4)}
                    </TableCell>
                    <TableCell className="text-right font-mono tabular-nums">
                      {formatCurrency(asset.average_price)}
                    </TableCell>
                    <TableCell className="text-right font-mono tabular-nums">
                      {formatCurrency(asset.current_price)}
                    </TableCell>
                    <TableCell className="text-right font-mono tabular-nums">
                      {formatCurrency(asset.position_value)}
                    </TableCell>
                    <TableCell className="text-right font-mono tabular-nums">
                      {gainLossSign}
                      {formatCurrency(asset.gain_loss)}
                    </TableCell>
                    <TableCell className="text-right font-mono tabular-nums">
                      {formatPercentage(asset.gain_loss_percent)}
                    </TableCell>
                  </TableRow>
                )
              })}
            </TableBody>
          </Table>
        </div>
      </CardContent>
    </Card>
  )
}
