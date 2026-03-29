import { AlertCircle } from "lucide-react"
import { Card, CardContent } from "@/components/ui/card"

interface ErrorAlertProps {
  message: string
}

export function ErrorAlert({ message }: ErrorAlertProps) {
  return (
    <Card>
      <CardContent className="flex items-start gap-3 p-4">
        <AlertCircle className="mt-0.5 size-4 shrink-0 text-muted-foreground" />
        <p className="text-sm text-muted-foreground">{message}</p>
      </CardContent>
    </Card>
  )
}
