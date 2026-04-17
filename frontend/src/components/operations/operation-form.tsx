"use client"

import * as React from "react"
import { useForm, useWatch } from "react-hook-form"
import { zodResolver } from "@hookform/resolvers/zod"
import { toast } from "sonner"
import { format } from "date-fns"

import { operationCreateSchema, type OperationCreateInput } from "@/lib/validators"
import { useCreateOperation } from "@/hooks/use-operations"
import type { PortfolioResponse } from "@/types"
import {
  Dialog,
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
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group"

interface OperationFormProps {
  open: boolean
  onOpenChange: (open: boolean) => void
  portfolios: PortfolioResponse[]
  defaultPortfolioId?: string
}

export function OperationForm({
  open,
  onOpenChange,
  portfolios,
  defaultPortfolioId,
}: OperationFormProps) {
  const createOperation = useCreateOperation()

  const {
    register,
    control,
    handleSubmit,
    setValue,
    reset,
    formState: { errors, isSubmitting },
  } = useForm<OperationCreateInput>({
    resolver: zodResolver(operationCreateSchema),
    defaultValues: {
      portfolio_id: defaultPortfolioId ?? "",
      asset_symbol: "",
      operation_type: "BUY",
      quantity: "",
      price: "",
      fees: "0",
      operation_date: format(new Date(), "yyyy-MM-dd"),
      notes: "",
    },
  })

  const portfolioId = useWatch({ control, name: "portfolio_id" })
  const operationType = useWatch({ control, name: "operation_type" })

  React.useEffect(() => {
    if (defaultPortfolioId) {
      setValue("portfolio_id", defaultPortfolioId)
    }
  }, [defaultPortfolioId, setValue])

  const onSubmit = async (values: OperationCreateInput) => {
    try {
      await createOperation.mutateAsync(values)
      toast.success("Operation recorded successfully.")
      reset({
        portfolio_id: values.portfolio_id,
        asset_symbol: "",
        operation_type: "BUY",
        quantity: "",
        price: "",
        fees: "0",
        operation_date: format(new Date(), "yyyy-MM-dd"),
        notes: "",
      })
      onOpenChange(false)
    } catch (err) {
      const message =
        err instanceof Error ? err.message : "Failed to record operation"
      toast.error(message)
    }
  }

  const handleOpenChange = (nextOpen: boolean) => {
    if (!nextOpen) reset()
    onOpenChange(nextOpen)
  }

  return (
    <Dialog open={open} onOpenChange={handleOpenChange}>
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle>Record Operation</DialogTitle>
          <DialogDescription>
            Log a buy or sell transaction for a portfolio.
          </DialogDescription>
        </DialogHeader>

        <form
          id="operation-form"
          onSubmit={handleSubmit(onSubmit)}
          className="flex flex-col gap-4"
        >
          {/* Portfolio */}
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="op-portfolio">Portfolio</Label>
            <Select
              value={portfolioId}
              onValueChange={(val) => {
                if (val) setValue("portfolio_id", val, { shouldValidate: true })
              }}
            >
              <SelectTrigger id="op-portfolio" className="w-full">
                <SelectValue placeholder="Select a portfolio" />
              </SelectTrigger>
              <SelectContent>
                <SelectGroup>
                  {portfolios.map((p) => (
                    <SelectItem key={p.id} value={p.id}>
                      {p.name}
                    </SelectItem>
                  ))}
                </SelectGroup>
              </SelectContent>
            </Select>
            {errors.portfolio_id && (
              <p className="text-xs text-destructive">
                {errors.portfolio_id.message}
              </p>
            )}
          </div>

          {/* Symbol */}
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="op-symbol">Symbol</Label>
            <Input
              id="op-symbol"
              placeholder="e.g. AAPL"
              aria-invalid={!!errors.asset_symbol}
              {...register("asset_symbol")}
            />
            {errors.asset_symbol && (
              <p className="text-xs text-destructive">
                {errors.asset_symbol.message}
              </p>
            )}
          </div>

          {/* Operation type */}
          <div className="flex flex-col gap-1.5">
            <Label>Type</Label>
            <RadioGroup
              value={operationType}
              onValueChange={(val) =>
                setValue("operation_type", val as "BUY" | "SELL", {
                  shouldValidate: true,
                })
              }
              className="flex flex-row gap-4"
            >
              <div className="flex items-center gap-2">
                <RadioGroupItem id="type-buy" value="BUY" />
                <Label htmlFor="type-buy" className="font-normal cursor-pointer">
                  Buy
                </Label>
              </div>
              <div className="flex items-center gap-2">
                <RadioGroupItem id="type-sell" value="SELL" />
                <Label htmlFor="type-sell" className="font-normal cursor-pointer">
                  Sell
                </Label>
              </div>
            </RadioGroup>
            {errors.operation_type && (
              <p className="text-xs text-destructive">
                {errors.operation_type.message}
              </p>
            )}
          </div>

          {/* Quantity and Price */}
          <div className="grid grid-cols-2 gap-3">
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="op-quantity">Quantity</Label>
              <Input
                id="op-quantity"
                type="number"
                step="any"
                min="0"
                placeholder="0.00"
                aria-invalid={!!errors.quantity}
                {...register("quantity")}
              />
              {errors.quantity && (
                <p className="text-xs text-destructive">
                  {errors.quantity.message}
                </p>
              )}
            </div>
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="op-price">Price</Label>
              <Input
                id="op-price"
                type="number"
                step="any"
                min="0"
                placeholder="0.00"
                aria-invalid={!!errors.price}
                {...register("price")}
              />
              {errors.price && (
                <p className="text-xs text-destructive">
                  {errors.price.message}
                </p>
              )}
            </div>
          </div>

          {/* Fees and Date */}
          <div className="grid grid-cols-2 gap-3">
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="op-fees">Fees</Label>
              <Input
                id="op-fees"
                type="number"
                step="any"
                min="0"
                placeholder="0.00"
                aria-invalid={!!errors.fees}
                {...register("fees")}
              />
              {errors.fees && (
                <p className="text-xs text-destructive">
                  {errors.fees.message}
                </p>
              )}
            </div>
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="op-date">Date</Label>
              <Input
                id="op-date"
                type="date"
                aria-invalid={!!errors.operation_date}
                {...register("operation_date")}
              />
              {errors.operation_date && (
                <p className="text-xs text-destructive">
                  {errors.operation_date.message}
                </p>
              )}
            </div>
          </div>

          {/* Notes */}
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="op-notes">
              Notes <span className="text-muted-foreground">(optional)</span>
            </Label>
            <Textarea
              id="op-notes"
              placeholder="Any additional notes…"
              rows={2}
              aria-invalid={!!errors.notes}
              {...register("notes")}
            />
            {errors.notes && (
              <p className="text-xs text-destructive">
                {errors.notes.message}
              </p>
            )}
          </div>
        </form>

        <DialogFooter showCloseButton>
          <Button
            type="submit"
            form="operation-form"
            disabled={isSubmitting || createOperation.isPending}
          >
            {isSubmitting || createOperation.isPending
              ? "Saving…"
              : "Record Operation"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
