import { useMutation } from "@tanstack/react-query"
import { apiClient } from "@/lib/api-client"
import type { ExtractionResponse } from "@/types"

export function useDocumentExtraction() {
  return useMutation<ExtractionResponse, Error, File>({
    mutationFn: (file: File) => {
      const formData = new FormData()
      formData.append("file", file)
      return apiClient.upload<ExtractionResponse>(
        "/api/v1/documents/extract",
        formData
      )
    },
  })
}
