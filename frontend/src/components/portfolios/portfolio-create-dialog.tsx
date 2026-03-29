"use client"

import * as React from "react"
import { useForm } from "react-hook-form"
import { zodResolver } from "@hookform/resolvers/zod"
import { toast } from "sonner"
import { PlusIcon } from "lucide-react"

import { portfolioCreateSchema, type PortfolioCreateInput } from "@/lib/validators"
import { useCreatePortfolio } from "@/hooks/use-portfolios"
import {
  Dialog,
  DialogTrigger,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogDescription,
  DialogFooter,
} from "@/components/ui/dialog"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Textarea } from "@/components/ui/textarea"
import {
  Select,
  SelectTrigger,
  SelectValue,
  SelectContent,
  SelectGroup,
  SelectItem,
} from "@/components/ui/select"

const CURRENCIES = [
  { value: "USD", label: "USD — US Dollar" },
  { value: "EUR", label: "EUR — Euro" },
  { value: "GBP", label: "GBP — British Pound" },
  { value: "MXN", label: "MXN — Mexican Peso" },
]

interface PortfolioCreateDialogProps {
  open: boolean
  onOpenChange: (open: boolean) => void
}

export function PortfolioCreateDialog({
  open,
  onOpenChange,
}: PortfolioCreateDialogProps) {
  const createPortfolio = useCreatePortfolio()

  const {
    register,
    handleSubmit,
    setValue,
    watch,
    reset,
    formState: { errors, isSubmitting },
  } = useForm<PortfolioCreateInput>({
    resolver: zodResolver(portfolioCreateSchema),
    defaultValues: {
      name: "",
      description: "",
      base_currency: "USD",
    },
  })

  const currencyValue = watch("base_currency")

  const onSubmit = async (values: PortfolioCreateInput) => {
    try {
      await createPortfolio.mutateAsync(values)
      toast.success("Portfolio created successfully.")
      reset()
      onOpenChange(false)
    } catch (err) {
      const message =
        err instanceof Error ? err.message : "Failed to create portfolio"
      toast.error(message)
    }
  }

  const handleOpenChange = (nextOpen: boolean) => {
    if (!nextOpen) reset()
    onOpenChange(nextOpen)
  }

  return (
    <Dialog open={open} onOpenChange={handleOpenChange}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Create Portfolio</DialogTitle>
          <DialogDescription>
            Add a new portfolio to track your investments.
          </DialogDescription>
        </DialogHeader>

        <form
          id="portfolio-create-form"
          onSubmit={handleSubmit(onSubmit)}
          className="flex flex-col gap-4"
        >
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="portfolio-name">Name</Label>
            <Input
              id="portfolio-name"
              placeholder="e.g. Growth Portfolio"
              aria-invalid={!!errors.name}
              {...register("name")}
            />
            {errors.name && (
              <p className="text-xs text-destructive">{errors.name.message}</p>
            )}
          </div>

          <div className="flex flex-col gap-1.5">
            <Label htmlFor="portfolio-description">
              Description{" "}
              <span className="text-muted-foreground">(optional)</span>
            </Label>
            <Textarea
              id="portfolio-description"
              placeholder="A brief description of this portfolio…"
              rows={3}
              aria-invalid={!!errors.description}
              {...register("description")}
            />
            {errors.description && (
              <p className="text-xs text-destructive">
                {errors.description.message}
              </p>
            )}
          </div>

          <div className="flex flex-col gap-1.5">
            <Label htmlFor="portfolio-currency">Base Currency</Label>
            <Select
              value={currencyValue}
              onValueChange={(val) => {
                if (val) setValue("base_currency", val, { shouldValidate: true })
              }}
            >
              <SelectTrigger id="portfolio-currency" className="w-full">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectGroup>
                  {CURRENCIES.map((c) => (
                    <SelectItem key={c.value} value={c.value}>
                      {c.label}
                    </SelectItem>
                  ))}
                </SelectGroup>
              </SelectContent>
            </Select>
            {errors.base_currency && (
              <p className="text-xs text-destructive">
                {errors.base_currency.message}
              </p>
            )}
          </div>
        </form>

        <DialogFooter showCloseButton>
          <Button
            type="submit"
            form="portfolio-create-form"
            disabled={isSubmitting || createPortfolio.isPending}
          >
            {isSubmitting || createPortfolio.isPending
              ? "Creating…"
              : "Create Portfolio"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
