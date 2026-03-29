"use client"

import * as React from "react"
import { toast } from "sonner"
import { FileText, Upload } from "lucide-react"
import { ApiError } from "@/lib/api-client"
import { useDocumentExtraction } from "@/hooks/use-documents"
import { PageHeader } from "@/components/shared/page-header"
import { EmptyState } from "@/components/shared/empty-state"
import { ErrorAlert } from "@/components/shared/error-alert"
import { StatCard } from "@/components/shared/stat-card"
import { Button } from "@/components/ui/button"
import { Label } from "@/components/ui/label"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Skeleton } from "@/components/ui/skeleton"
import { Badge } from "@/components/ui/badge"
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"

export default function DocumentsPage() {
  const [selectedFile, setSelectedFile] = React.useState<File | null>(null)
  const [isUnderDevelopment, setIsUnderDevelopment] = React.useState(false)
  const fileInputRef = React.useRef<HTMLInputElement>(null)

  const { mutate: extract, data, isPending, error, reset } = useDocumentExtraction()

  function handleFileChange(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0] ?? null
    setSelectedFile(file)
    reset()
    setIsUnderDevelopment(false)
  }

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    if (!selectedFile) return

    setIsUnderDevelopment(false)

    extract(selectedFile, {
      onSuccess: (result) => {
        toast.success(
          `Extracted ${result.total_extracted} operation(s) from ${result.filename}`
        )
      },
      onError: (err) => {
        if (err instanceof ApiError && err.statusCode === 501) {
          setIsUnderDevelopment(true)
        } else {
          toast.error(err.message)
        }
      },
    })
  }

  function handleSelectFile() {
    fileInputRef.current?.click()
  }

  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        title="Document Extraction"
        description="Upload financial documents to extract and classify operations using OCR."
      />

      <form onSubmit={handleSubmit} className="flex flex-col gap-3">
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="doc-file">Document File</Label>
          <div className="flex items-center gap-2">
            <input
              ref={fileInputRef}
              id="doc-file"
              type="file"
              accept=".pdf,.png,.jpg,.jpeg,.tiff,.bmp"
              onChange={handleFileChange}
              className="sr-only"
              aria-label="Upload document"
            />
            <Button
              type="button"
              variant="outline"
              onClick={handleSelectFile}
              className="gap-2"
            >
              <Upload className="size-4" />
              {selectedFile ? "Change file" : "Choose file"}
            </Button>
            {selectedFile && (
              <span className="text-sm text-muted-foreground font-mono truncate max-w-xs">
                {selectedFile.name}
              </span>
            )}
          </div>
          {selectedFile && (
            <p className="text-xs text-muted-foreground">
              {(selectedFile.size / 1024).toFixed(1)} KB &middot;{" "}
              {selectedFile.type || "unknown type"}
            </p>
          )}
        </div>

        <div>
          <Button type="submit" disabled={isPending || !selectedFile}>
            {isPending ? "Extracting…" : "Extract Operations"}
          </Button>
        </div>
      </form>

      {isUnderDevelopment && (
        <Card>
          <CardContent className="p-4">
            <p className="text-sm text-muted-foreground">
              This feature is under development. Document extraction will be
              available in a future release.
            </p>
          </CardContent>
        </Card>
      )}

      {error && !isUnderDevelopment && <ErrorAlert message={error.message} />}

      {isPending && (
        <div className="flex flex-col gap-4">
          <div className="grid grid-cols-2 gap-3">
            <Skeleton className="h-20 rounded-lg" />
            <Skeleton className="h-20 rounded-lg" />
          </div>
          <Skeleton className="h-32 w-full rounded-xl" />
          <Skeleton className="h-48 w-full rounded-xl" />
        </div>
      )}

      {data && !isPending && (
        <div className="flex flex-col gap-4">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <StatCard
              label="Operations Extracted"
              value={String(data.total_extracted)}
              description={data.filename}
            />
            <StatCard
              label="Confidence"
              value={
                data.confidence !== null
                  ? `${(data.confidence * 100).toFixed(1)}%`
                  : "N/A"
              }
              description="OCR confidence score"
            />
          </div>

          {data.raw_text && (
            <Card>
              <CardHeader className="pb-2">
                <CardTitle className="text-sm font-medium text-muted-foreground">
                  Extracted Text (OCR)
                </CardTitle>
              </CardHeader>
              <CardContent className="p-4 pt-0">
                <pre className="max-h-40 overflow-y-auto whitespace-pre-wrap text-xs font-mono text-muted-foreground bg-muted rounded-md p-3">
                  {data.raw_text}
                </pre>
              </CardContent>
            </Card>
          )}

          {data.operations.length > 0 ? (
            <Card>
              <CardHeader className="pb-2">
                <CardTitle className="text-sm font-medium text-muted-foreground">
                  Extracted Operations ({data.total_extracted})
                </CardTitle>
              </CardHeader>
              <CardContent className="p-0">
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Date</TableHead>
                      <TableHead>Description</TableHead>
                      <TableHead>Type</TableHead>
                      <TableHead className="text-right font-mono">Amount</TableHead>
                      <TableHead>Currency</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {data.operations.map((op, i) => (
                      <TableRow key={i}>
                        <TableCell className="font-mono text-xs">
                          {op.date ?? <span className="text-muted-foreground">—</span>}
                        </TableCell>
                        <TableCell className="max-w-xs truncate text-sm">
                          {op.description ?? (
                            <span className="text-muted-foreground text-xs font-mono">
                              {op.raw_text.slice(0, 40)}
                            </span>
                          )}
                        </TableCell>
                        <TableCell>
                          {op.operation_type ? (
                            <Badge variant="outline">{op.operation_type}</Badge>
                          ) : (
                            <span className="text-muted-foreground text-xs">—</span>
                          )}
                        </TableCell>
                        <TableCell className="text-right font-mono">
                          {op.amount !== null ? (
                            op.amount.toLocaleString(undefined, {
                              minimumFractionDigits: 2,
                              maximumFractionDigits: 2,
                            })
                          ) : (
                            <span className="text-muted-foreground">—</span>
                          )}
                        </TableCell>
                        <TableCell className="font-mono text-xs">
                          {op.currency ?? (
                            <span className="text-muted-foreground">—</span>
                          )}
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </CardContent>
            </Card>
          ) : (
            <EmptyState
              icon={FileText}
              title="No operations found"
              description="The document was processed but no structured operations could be extracted."
            />
          )}
        </div>
      )}

      {!data && !isPending && !error && !isUnderDevelopment && (
        <EmptyState
          icon={FileText}
          title="Upload a document to extract operations"
          description="Supports PDF, PNG, JPEG, and TIFF files. The AI will extract and classify financial operations."
        />
      )}
    </div>
  )
}
