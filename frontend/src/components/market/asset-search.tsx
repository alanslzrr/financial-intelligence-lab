"use client"

import * as React from "react"
import { Search } from "lucide-react"
import { useAssetSearch } from "@/hooks/use-market"
import { Input } from "@/components/ui/input"
import { Badge } from "@/components/ui/badge"
import { Skeleton } from "@/components/ui/skeleton"

interface AssetSearchProps {
  onSelect: (symbol: string) => void
}

export function AssetSearch({ onSelect }: AssetSearchProps) {
  const [query, setQuery] = React.useState("")
  const [isOpen, setIsOpen] = React.useState(false)
  const containerRef = React.useRef<HTMLDivElement>(null)

  const { data: rawResults, isFetching } = useAssetSearch(query)

  // deduplicate by symbol — twelve data and local db can return the same ticker
  const results = React.useMemo(() => {
    if (!rawResults) return rawResults
    const seen = new Set<string>()
    return rawResults.filter((a) => {
      if (seen.has(a.symbol)) return false
      seen.add(a.symbol)
      return true
    })
  }, [rawResults])

  // Close dropdown when clicking outside
  React.useEffect(() => {
    function handleClickOutside(e: MouseEvent) {
      if (
        containerRef.current &&
        !containerRef.current.contains(e.target as Node)
      ) {
        setIsOpen(false)
      }
    }
    document.addEventListener("mousedown", handleClickOutside)
    return () => document.removeEventListener("mousedown", handleClickOutside)
  }, [])

  function handleSelect(symbol: string) {
    onSelect(symbol)
    setQuery("")
    setIsOpen(false)
  }

  const showDropdown = isOpen && query.length >= 2

  return (
    <div ref={containerRef} className="relative w-full max-w-md">
      <div className="relative">
        <Search className="absolute left-2.5 top-1/2 -translate-y-1/2 size-3.5 text-muted-foreground pointer-events-none" />
        <Input
          type="search"
          placeholder="Search assets by symbol or name…"
          value={query}
          onChange={(e) => {
            setQuery(e.target.value)
            setIsOpen(true)
          }}
          onFocus={() => setIsOpen(true)}
          className="pl-8"
          autoComplete="off"
        />
      </div>

      {showDropdown && (
        <div className="absolute z-50 mt-1 w-full rounded-lg border border-border bg-popover shadow-sm overflow-hidden">
          {isFetching && (
            <div className="flex flex-col gap-2 p-2">
              {Array.from({ length: 3 }).map((_, i) => (
                <div key={i} className="flex items-center gap-2 px-2 py-1">
                  <Skeleton className="h-4 w-16" />
                  <Skeleton className="h-4 w-32" />
                </div>
              ))}
            </div>
          )}

          {!isFetching && results && results.length === 0 && (
            <p className="px-3 py-4 text-sm text-muted-foreground text-center">
              No assets found for &ldquo;{query}&rdquo;
            </p>
          )}

          {!isFetching && results && results.length > 0 && (
            <ul role="listbox" className="max-h-64 overflow-y-auto py-1">
              {results.map((asset) => (
                <li
                  key={asset.symbol}
                  role="option"
                  aria-selected={false}
                  className="flex items-center justify-between gap-3 px-3 py-2 cursor-pointer hover:bg-muted/50 transition-colors"
                  onClick={() => handleSelect(asset.symbol)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter" || e.key === " ") {
                      handleSelect(asset.symbol)
                    }
                  }}
                  tabIndex={0}
                >
                  <div className="flex items-center gap-2 min-w-0">
                    <span className="font-mono text-sm font-medium shrink-0">
                      {asset.symbol}
                    </span>
                    <span className="text-sm text-muted-foreground truncate">
                      {asset.name}
                    </span>
                  </div>
                  <Badge variant="outline" className="shrink-0 text-xs">
                    {asset.asset_type}
                  </Badge>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </div>
  )
}
