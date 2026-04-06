import { format, formatDistanceToNow, parseISO } from "date-fns"

/**
 * Ensure a date string is in ISO 8601 datetime format for the backend.
 * Converts "2024-01-01" → "2024-01-01T00:00:00" so Pydantic's `datetime`
 * parser accepts it. Already-valid datetime strings pass through unchanged.
 */
export function toISODateTime(dateStr: string): string {
  if (!dateStr) return dateStr
  // Already has a time component (contains T or space separator)
  if (/[T _t]/.test(dateStr)) return dateStr
  return `${dateStr}T00:00:00`
}

/**
 * Format a numeric amount as a currency string.
 * Falls back to USD if the currency code is invalid.
 */
export function formatCurrency(
  amount: number | string,
  currency: string = "USD"
): string {
  const numeric = typeof amount === "string" ? parseFloat(amount) : amount
  if (isNaN(numeric)) return "-"
  try {
    return new Intl.NumberFormat("en-US", {
      style: "currency",
      currency,
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
    }).format(numeric)
  } catch {
    return new Intl.NumberFormat("en-US", {
      style: "currency",
      currency: "USD",
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
    }).format(numeric)
  }
}

/**
 * Format a decimal ratio or plain percentage value as a percentage string.
 * Values between -1 and 1 are treated as ratios (multiplied by 100).
 * Values outside that range are treated as already-scaled percentages.
 */
export function formatPercentage(value: number | string): string {
  const numeric = typeof value === "string" ? parseFloat(value) : value
  if (isNaN(numeric)) return "-"
  const scaled =
    numeric >= -1 && numeric <= 1 ? numeric * 100 : numeric
  const sign = scaled > 0 ? "+" : ""
  return `${sign}${scaled.toFixed(2)}%`
}

/**
 * Format a number with a given number of decimal places.
 * Defaults to 2 decimal places.
 */
export function formatNumber(
  value: number | string,
  decimals: number = 2
): string {
  const numeric = typeof value === "string" ? parseFloat(value) : value
  if (isNaN(numeric)) return "-"
  return new Intl.NumberFormat("en-US", {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  }).format(numeric)
}

/**
 * Format an ISO date string as a short date: "MMM d, yyyy" (e.g. "Jan 1, 2024").
 */
export function formatDate(iso: string): string {
  if (!iso) return "-"
  try {
    return format(parseISO(iso), "MMM d, yyyy")
  } catch {
    return "-"
  }
}

/**
 * Format an ISO date string as a full date-time: "MMM d, yyyy HH:mm" (e.g. "Jan 1, 2024 14:30").
 */
export function formatDateTime(iso: string): string {
  if (!iso) return "-"
  try {
    return format(parseISO(iso), "MMM d, yyyy HH:mm")
  } catch {
    return "-"
  }
}

/**
 * Format an ISO date string as a relative time string (e.g. "3 hours ago").
 */
export function formatRelativeTime(iso: string): string {
  if (!iso) return "-"
  try {
    return formatDistanceToNow(parseISO(iso), { addSuffix: true })
  } catch {
    return "-"
  }
}
