"use client"

import type { PortfolioResponse } from "@/types"
import {
  Select,
  SelectTrigger,
  SelectValue,
  SelectContent,
  SelectItem,
} from "@/components/ui/select"

interface PortfolioSelectorProps {
  portfolios: PortfolioResponse[]
  value: string
  onChange: (id: string) => void
}

export function PortfolioSelector({
  portfolios,
  value,
  onChange,
}: PortfolioSelectorProps) {
  const handleChange = (newValue: string | null) => {
    if (newValue !== null) onChange(newValue)
  }

  return (
    <Select value={value} onValueChange={handleChange}>
      <SelectTrigger className="w-48">
        <SelectValue placeholder="Select portfolio" />
      </SelectTrigger>
      <SelectContent>
        {portfolios.map((portfolio) => (
          <SelectItem key={portfolio.id} value={portfolio.id}>
            {portfolio.name}
          </SelectItem>
        ))}
      </SelectContent>
    </Select>
  )
}
