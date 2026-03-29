"use client"

import { toast } from "sonner"
import { TrashIcon } from "lucide-react"

import { useDeletePortfolio } from "@/hooks/use-portfolios"
import {
  AlertDialog,
  AlertDialogContent,
  AlertDialogHeader,
  AlertDialogMedia,
  AlertDialogTitle,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogAction,
  AlertDialogCancel,
} from "@/components/ui/alert-dialog"

interface PortfolioDeleteDialogProps {
  portfolioId: string
  portfolioName: string
  open: boolean
  onOpenChange: (open: boolean) => void
}

export function PortfolioDeleteDialog({
  portfolioId,
  portfolioName,
  open,
  onOpenChange,
}: PortfolioDeleteDialogProps) {
  const deletePortfolio = useDeletePortfolio()

  const handleConfirm = async () => {
    try {
      await deletePortfolio.mutateAsync(portfolioId)
      toast.success(`"${portfolioName}" has been deleted.`)
      onOpenChange(false)
    } catch (err) {
      const message =
        err instanceof Error ? err.message : "Failed to delete portfolio"
      toast.error(message)
    }
  }

  return (
    <AlertDialog open={open} onOpenChange={onOpenChange}>
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogMedia>
            <TrashIcon />
          </AlertDialogMedia>
          <AlertDialogTitle>Delete Portfolio</AlertDialogTitle>
          <AlertDialogDescription>
            Are you sure you want to delete{" "}
            <span className="font-medium text-foreground">
              &ldquo;{portfolioName}&rdquo;
            </span>
            ? This action cannot be undone and all associated data will be
            permanently removed.
          </AlertDialogDescription>
        </AlertDialogHeader>
        <AlertDialogFooter>
          <AlertDialogCancel disabled={deletePortfolio.isPending}>
            Cancel
          </AlertDialogCancel>
          <AlertDialogAction
            variant="destructive"
            onClick={handleConfirm}
            disabled={deletePortfolio.isPending}
          >
            {deletePortfolio.isPending ? "Deleting…" : "Delete"}
          </AlertDialogAction>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  )
}
