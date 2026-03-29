"use client"

import { usePathname } from "next/navigation"
import Link from "next/link"
import { SidebarTrigger } from "@/components/ui/sidebar"
import { Separator } from "@/components/ui/separator"
import {
  Breadcrumb,
  BreadcrumbList,
  BreadcrumbItem,
  BreadcrumbLink,
  BreadcrumbPage,
  BreadcrumbSeparator,
} from "@/components/ui/breadcrumb"

const ROUTE_LABELS: Record<string, string> = {
  "": "Dashboard",
  portfolios: "Portfolios",
  operations: "Operations",
  market: "Market",
  profile: "Profile",
  analysis: "AI Analysis",
  sentiment: "Sentiment",
  prediction: "Prediction",
  optimization: "Optimization",
  rebalancing: "Rebalancing",
  documents: "Documents",
}

function toLabel(segment: string): string {
  return (
    ROUTE_LABELS[segment] ??
    segment
      .replace(/-/g, " ")
      .replace(/\b\w/g, (c) => c.toUpperCase())
  )
}

export function TopBar() {
  const pathname = usePathname()

  // Build breadcrumb segments from the current path
  const rawSegments = pathname.split("/").filter(Boolean)

  // If root, show just "Dashboard"
  const segments =
    rawSegments.length === 0 ? [{ label: "Dashboard", href: "/" }] : [
      { label: "Dashboard", href: "/" },
      ...rawSegments.map((seg, idx) => ({
        label: toLabel(seg),
        href: "/" + rawSegments.slice(0, idx + 1).join("/"),
      })),
    ]

  return (
    <header className="flex h-12 shrink-0 items-center gap-2 border-b border-border px-4">
      <SidebarTrigger className="-ml-1" />
      <Separator orientation="vertical" className="mx-1 h-4" />
      <Breadcrumb>
        <BreadcrumbList>
          {segments.map((seg, idx) => {
            const isLast = idx === segments.length - 1
            return (
              <span key={seg.href} className="flex items-center gap-1.5">
                {idx > 0 && <BreadcrumbSeparator />}
                <BreadcrumbItem>
                  {isLast ? (
                    <BreadcrumbPage>{seg.label}</BreadcrumbPage>
                  ) : (
                    <BreadcrumbLink render={<Link href={seg.href} />}>
                      {seg.label}
                    </BreadcrumbLink>
                  )}
                </BreadcrumbItem>
              </span>
            )
          })}
        </BreadcrumbList>
      </Breadcrumb>
    </header>
  )
}
