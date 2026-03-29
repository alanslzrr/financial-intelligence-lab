import { format } from "date-fns"
import type { AnalysisResponse } from "@/types"
import {
  Accordion,
  AccordionItem,
  AccordionTrigger,
  AccordionContent,
} from "@/components/ui/accordion"
import { Badge } from "@/components/ui/badge"

interface AnalysisHistoryProps {
  analyses: AnalysisResponse[]
}

function formatDate(dateStr: string) {
  try {
    return format(new Date(dateStr), "MMM d, yyyy HH:mm")
  } catch {
    return dateStr
  }
}

export function AnalysisHistory({ analyses }: AnalysisHistoryProps) {
  if (analyses.length === 0) {
    return (
      <p className="text-sm text-muted-foreground">
        No analysis history available.
      </p>
    )
  }

  return (
    <Accordion>
      {analyses.map((analysis) => {
        const label =
          analysis.analysis_type === "ASSET"
            ? analysis.asset_symbol ?? "Asset"
            : `Portfolio ${analysis.portfolio_id ?? ""}`

        return (
          <AccordionItem key={analysis.id} value={analysis.id}>
            <AccordionTrigger>
              <div className="flex items-center gap-2 pr-2 min-w-0">
                <Badge variant="secondary" className="shrink-0">
                  {analysis.analysis_type}
                </Badge>
                <span className="font-mono text-sm font-medium shrink-0">
                  {label}
                </span>
                <span className="text-xs text-muted-foreground truncate hidden sm:block">
                  {formatDate(analysis.generated_at)}
                </span>
              </div>
            </AccordionTrigger>
            <AccordionContent>
              <div className="flex flex-col gap-2 pt-1">
                <p className="text-xs text-muted-foreground font-mono sm:hidden">
                  {formatDate(analysis.generated_at)}
                </p>
                <p className="text-sm text-foreground leading-relaxed whitespace-pre-wrap">
                  {analysis.analysis_text}
                </p>
              </div>
            </AccordionContent>
          </AccordionItem>
        )
      })}
    </Accordion>
  )
}
