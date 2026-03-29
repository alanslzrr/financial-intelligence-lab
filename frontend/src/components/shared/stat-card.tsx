import { Card, CardContent } from "@/components/ui/card"

interface StatCardProps {
  label: string
  value: string
  description?: string
}

export function StatCard({ label, value, description }: StatCardProps) {
  return (
    <Card>
      <CardContent className="p-6">
        <p className="text-sm text-muted-foreground">{label}</p>
        <p className="mt-1 text-2xl font-bold font-mono tracking-tight">
          {value}
        </p>
        {description && (
          <p className="mt-1 text-xs text-muted-foreground">{description}</p>
        )}
      </CardContent>
    </Card>
  )
}
