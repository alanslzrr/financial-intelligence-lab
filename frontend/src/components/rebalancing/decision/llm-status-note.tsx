import { Info } from "lucide-react"
import type { LLMStatus } from "@/types"

interface LLMStatusNoteProps {
  status: LLMStatus
}

export function LLMStatusNote({ status }: LLMStatusNoteProps) {
  if (status === "ok") return null
  return (
    <div className="flex items-start gap-2 rounded-md border border-dashed border-amber-500/40 bg-amber-500/5 px-3 py-2 text-xs text-amber-600 dark:text-amber-400">
      <Info className="size-3.5 shrink-0 mt-0.5" />
      <span>
        LLM unavailable — this block reflects deterministic rules only.
      </span>
    </div>
  )
}
