"use client"

import {
  Table,
  TableHeader,
  TableBody,
  TableHead,
  TableRow,
  TableCell,
} from "@/components/ui/table"
import type { PriceForecast } from "@/types"

interface ForecastTableProps {
  forecasts: PriceForecast[]
}

function fmt(v: number | null) {
  return v !== null ? `$${v.toFixed(2)}` : "—"
}

export function ForecastTable({ forecasts }: ForecastTableProps) {
  return (
    <div className="max-h-[26rem] overflow-y-auto">
      <Table>
        <TableHeader>
          <TableRow>
            <TableHead>Date</TableHead>
            <TableHead className="text-right">Predicted</TableHead>
            <TableHead className="text-right">Lower</TableHead>
            <TableHead className="text-right">Upper</TableHead>
            <TableHead className="text-right">Spread</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {forecasts.map((f) => {
            const spread =
              f.confidence_upper !== null && f.confidence_lower !== null
                ? f.confidence_upper - f.confidence_lower
                : null
            return (
              <TableRow key={f.date}>
                <TableCell className="text-muted-foreground">
                  {new Date(f.date).toLocaleDateString(undefined, {
                    month: "short",
                    day: "numeric",
                    year: "numeric",
                  })}
                </TableCell>
                <TableCell className="text-right font-mono">
                  {fmt(f.predicted_price)}
                </TableCell>
                <TableCell className="text-right font-mono text-muted-foreground">
                  {fmt(f.confidence_lower)}
                </TableCell>
                <TableCell className="text-right font-mono text-muted-foreground">
                  {fmt(f.confidence_upper)}
                </TableCell>
                <TableCell className="text-right font-mono text-muted-foreground">
                  {spread !== null ? `$${spread.toFixed(2)}` : "—"}
                </TableCell>
              </TableRow>
            )
          })}
        </TableBody>
      </Table>
    </div>
  )
}
