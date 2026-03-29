"use client"

import Link from "next/link"
import {
  LayoutDashboard,
  Briefcase,
  ArrowLeftRight,
  TrendingUp,
  Brain,
  MessageSquare,
  LineChart,
  Target,
  RefreshCw,
  FileText,
  type LucideIcon,
} from "lucide-react"

import { useAuth } from "@/providers/auth-provider"
import { Card, CardHeader, CardTitle, CardDescription, CardContent } from "@/components/ui/card"
import { PageHeader } from "@/components/shared/page-header"

interface NavSection {
  title: string
  description: string
  href: string
  icon: LucideIcon
}

const sections: NavSection[] = [
  {
    title: "Portfolios",
    description: "Manage your investment portfolios and track performance",
    href: "/portfolios",
    icon: Briefcase,
  },
  {
    title: "Operations",
    description: "View and record buy, sell, and transfer operations",
    href: "/operations",
    icon: ArrowLeftRight,
  },
  {
    title: "Market",
    description: "Real-time market data, quotes, and price history",
    href: "/market",
    icon: TrendingUp,
  },
  {
    title: "AI Analysis",
    description: "Deep AI-driven analysis of your holdings and market trends",
    href: "/analysis",
    icon: Brain,
  },
  {
    title: "Sentiment",
    description: "News and social sentiment analysis for your assets",
    href: "/sentiment",
    icon: MessageSquare,
  },
  {
    title: "Prediction",
    description: "Machine learning price forecasts and trend signals",
    href: "/prediction",
    icon: LineChart,
  },
  {
    title: "Optimization",
    description: "Portfolio optimization using modern portfolio theory",
    href: "/optimization",
    icon: Target,
  },
  {
    title: "Rebalancing",
    description: "Automated rebalancing suggestions and execution",
    href: "/rebalancing",
    icon: RefreshCw,
  },
  {
    title: "Documents",
    description: "Upload and analyze financial documents with AI",
    href: "/documents",
    icon: FileText,
  },
]

export default function DashboardPage() {
  const { user } = useAuth()
  const displayName = user?.full_name?.split(" ")[0] ?? "there"

  return (
    <div className="flex flex-col gap-8">
      <PageHeader
        title={`Welcome back, ${displayName}`}
        description="Here's an overview of what's available in your Financial Intelligence Lab."
      />

      {/* Welcome summary card */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-sm font-medium text-muted-foreground">
            <LayoutDashboard className="size-4" />
            Overview
          </CardTitle>
        </CardHeader>
        <CardContent>
          <p className="text-sm text-muted-foreground">
            Use the navigation sidebar or the cards below to access any section
            of the platform. All AI-powered features are available under the{" "}
            <span className="font-medium text-foreground">AI &amp; Analytics</span>{" "}
            section.
          </p>
        </CardContent>
      </Card>

      {/* Navigation grid */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {sections.map((section) => (
          <Link key={section.href} href={section.href} className="group">
            <Card className="h-full transition-colors hover:bg-muted/50">
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <section.icon className="size-4 text-muted-foreground" />
                  {section.title}
                </CardTitle>
                <CardDescription>{section.description}</CardDescription>
              </CardHeader>
            </Card>
          </Link>
        ))}
      </div>
    </div>
  )
}
