import { Skeleton } from "@/components/ui/skeleton"

interface LoadingSkeletonProps {
  /** Number of skeleton cards to render. Defaults to 6. */
  count?: number
  /** Grid column classes. Defaults to a responsive 1/2/3 grid. */
  gridClassName?: string
}

export function LoadingSkeleton({
  count = 6,
  gridClassName = "grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3",
}: LoadingSkeletonProps) {
  return (
    <div className="flex flex-col gap-6">
      {/* Page header skeleton */}
      <div className="flex flex-col gap-2">
        <Skeleton className="h-6 w-48" />
        <Skeleton className="h-4 w-72" />
      </div>

      {/* Content grid skeleton */}
      <div className={gridClassName}>
        {Array.from({ length: count }).map((_, i) => (
          <div key={i} className="flex flex-col gap-3 rounded-xl border border-border p-4">
            <Skeleton className="h-4 w-24" />
            <Skeleton className="h-8 w-32" />
            <Skeleton className="h-3 w-full" />
            <Skeleton className="h-3 w-3/4" />
          </div>
        ))}
      </div>
    </div>
  )
}
