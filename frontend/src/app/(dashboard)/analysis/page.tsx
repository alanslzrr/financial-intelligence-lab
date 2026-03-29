"use client"

import { PageHeader } from "@/components/shared/page-header"
import { AssetAnalysisTab } from "@/components/analysis/asset-analysis-tab"
import { PortfolioAnalysisTab } from "@/components/analysis/portfolio-analysis-tab"
import {
  Tabs,
  TabsList,
  TabsTrigger,
  TabsContent,
} from "@/components/ui/tabs"

export default function AnalysisPage() {
  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        title="AI Analysis"
        description="Generate AI-powered analysis for individual assets or entire portfolios."
      />

      <Tabs defaultValue="asset">
        <TabsList>
          <TabsTrigger value="asset">Asset</TabsTrigger>
          <TabsTrigger value="portfolio">Portfolio</TabsTrigger>
        </TabsList>

        <TabsContent value="asset" className="mt-4">
          <AssetAnalysisTab />
        </TabsContent>

        <TabsContent value="portfolio" className="mt-4">
          <PortfolioAnalysisTab />
        </TabsContent>
      </Tabs>

      <p className="text-xs text-muted-foreground">
        AI analysis is generated using real-time market data and technical
        indicators. Results are for informational purposes only and do not
        constitute financial advice.
      </p>
    </div>
  )
}
