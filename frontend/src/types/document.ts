export interface ExtractedOperation {
  date: string | null
  description: string | null
  amount: number | null
  currency: string | null
  operation_type: string | null
  raw_text: string
}

export interface ExtractionResponse {
  filename: string
  raw_text: string
  operations: ExtractedOperation[]
  total_extracted: number
  confidence: number | null
}
