"use client"

import * as React from "react"
import { useRouter } from "next/navigation"
import { PlusIcon, Briefcase } from "lucide-react"

import { usePortfolios } from "@/hooks/use-portfolios"
import { PortfolioCard } from "@/components/portfolios/portfolio-card"
import { PortfolioCreateDialog } from "@/components/portfolios/portfolio-create-dialog"
import { PortfolioDeleteDialog } from "@/components/portfolios/portfolio-delete-dialog"
import { PageHeader } from "@/components/shared/page-header"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { EmptyState } from "@/components/shared/empty-state"
import { ErrorAlert } from "@/components/shared/error-alert"
import { Button } from "@/components/ui/button"

export default function PortfoliosPage() {
  const router = useRouter()
  const { data: portfolios, isLoading, error } = usePortfolios()

  const [createOpen, setCreateOpen] = React.useState(false)
  const [deleteTarget, setDeleteTarget] = React.useState<{
    id: string
    name: string
  } | null>(null)

  if (isLoading) {
    return (
      <LoadingSkeleton
        count={6}
        gridClassName="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3"
      />
    )
  }

  if (error) {
    return (
      <div className="flex flex-col gap-6">
        <PageHeader title="Portfolios" />
        <ErrorAlert
          message={
            error instanceof Error
              ? error.message
              : "Failed to load portfolios."
          }
        />
      </div>
    )
  }

  return (
    <div className="flex flex-col gap-6">
      <PageHeader title="Portfolios" description="Manage your investment portfolios.">
        <Button size="sm" onClick={() => setCreateOpen(true)}>
          <PlusIcon data-icon="inline-start" />
          New Portfolio
        </Button>
      </PageHeader>

      {portfolios && portfolios.length === 0 ? (
        <EmptyState
          icon={Briefcase}
          title="No portfolios yet"
          description="Create your first portfolio to start tracking your investments."
        />
      ) : (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {portfolios?.map((portfolio) => (
            <PortfolioCard
              key={portfolio.id}
              portfolio={portfolio}
              onView={() => router.push(`/portfolios/${portfolio.id}`)}
              onDelete={() =>
                setDeleteTarget({ id: portfolio.id, name: portfolio.name })
              }
            />
          ))}
        </div>
      )}

      <PortfolioCreateDialog open={createOpen} onOpenChange={setCreateOpen} />

      {deleteTarget && (
        <PortfolioDeleteDialog
          portfolioId={deleteTarget.id}
          portfolioName={deleteTarget.name}
          open={Boolean(deleteTarget)}
          onOpenChange={(open) => {
            if (!open) setDeleteTarget(null)
          }}
        />
      )}
    </div>
  )
}
