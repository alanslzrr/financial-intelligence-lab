"use client"

import type { OperationFilter } from "@/types"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import {
  Select,
  SelectTrigger,
  SelectValue,
  SelectContent,
  SelectGroup,
  SelectItem,
} from "@/components/ui/select"

interface OperationsFiltersProps {
  filters: Omit<OperationFilter, "portfolio_id" | "skip" | "limit">
  onFiltersChange: (
    filters: Omit<OperationFilter, "portfolio_id" | "skip" | "limit">
  ) => void
}

export function OperationsFilters({
  filters,
  onFiltersChange,
}: OperationsFiltersProps) {
  const handleSymbolChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    onFiltersChange({
      ...filters,
      asset_symbol: e.target.value || undefined,
    })
  }

  const handleTypeChange = (val: string | null) => {
    if (!val) return
    onFiltersChange({
      ...filters,
      operation_type:
        val === "ALL" ? undefined : (val as "BUY" | "SELL"),
    })
  }

  const handleDateFromChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    onFiltersChange({
      ...filters,
      date_from: e.target.value || undefined,
    })
  }

  const handleDateToChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    onFiltersChange({
      ...filters,
      date_to: e.target.value || undefined,
    })
  }

  return (
    <div className="flex flex-wrap items-end gap-3">
      <div className="flex flex-col gap-1.5">
        <Label htmlFor="filter-symbol" className="text-xs text-muted-foreground">
          Symbol
        </Label>
        <Input
          id="filter-symbol"
          placeholder="e.g. AAPL"
          value={filters.asset_symbol ?? ""}
          onChange={handleSymbolChange}
          className="h-8 w-32 text-sm"
        />
      </div>

      <div className="flex flex-col gap-1.5">
        <Label htmlFor="filter-type" className="text-xs text-muted-foreground">
          Type
        </Label>
        <Select
          value={filters.operation_type ?? "ALL"}
          onValueChange={handleTypeChange}
        >
          <SelectTrigger id="filter-type" size="sm" className="w-28">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            <SelectGroup>
              <SelectItem value="ALL">All</SelectItem>
              <SelectItem value="BUY">Buy</SelectItem>
              <SelectItem value="SELL">Sell</SelectItem>
            </SelectGroup>
          </SelectContent>
        </Select>
      </div>

      <div className="flex flex-col gap-1.5">
        <Label htmlFor="filter-date-from" className="text-xs text-muted-foreground">
          From
        </Label>
        <Input
          id="filter-date-from"
          type="date"
          value={filters.date_from ?? ""}
          onChange={handleDateFromChange}
          className="h-8 text-sm"
        />
      </div>

      <div className="flex flex-col gap-1.5">
        <Label htmlFor="filter-date-to" className="text-xs text-muted-foreground">
          To
        </Label>
        <Input
          id="filter-date-to"
          type="date"
          value={filters.date_to ?? ""}
          onChange={handleDateToChange}
          className="h-8 text-sm"
        />
      </div>
    </div>
  )
}
