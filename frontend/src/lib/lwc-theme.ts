import { ColorType, type DeepPartial, type ChartOptions } from "lightweight-charts"

/**
 * Convert any CSS color value to a plain rgba() string that lightweight-charts accepts.
 *
 * Strategy: paint the color on a 1x1 canvas, then read back the pixel.
 * This correctly resolves oklch, lab, lch, and all CSS Color Level 4 formats
 * including alpha channels, which ctx.fillStyle alone cannot always handle.
 */
function cssToRgba(color: string): string {
  const canvas = document.createElement("canvas")
  canvas.width = 1
  canvas.height = 1
  const ctx = canvas.getContext("2d", { willReadFrequently: true })
  if (!ctx) return "rgba(128,128,128,1)"

  // clear to transparent, draw a filled pixel with the target color
  ctx.clearRect(0, 0, 1, 1)
  ctx.fillStyle = color
  ctx.fillRect(0, 0, 1, 1)

  const [r, g, b, a] = ctx.getImageData(0, 0, 1, 1).data
  return `rgba(${r},${g},${b},${(a / 255).toFixed(3)})`
}

/**
 * Resolve a CSS custom property to a lightweight-charts compatible color string.
 */
export function resolveColorVar(varName: string): string {
  if (typeof window === "undefined") return "#888888"

  const raw = getComputedStyle(document.documentElement)
    .getPropertyValue(varName)
    .trim()

  if (!raw) return "#888888"
  return cssToRgba(raw)
}

export interface ResolvedColors {
  background: string
  foreground: string
  border: string
  mutedForeground: string
  chart1: string
  chart2: string
  chart3: string
  chart4: string
}

export function resolveAllColors(): ResolvedColors {
  return {
    background: resolveColorVar("--background"),
    foreground: resolveColorVar("--foreground"),
    border: resolveColorVar("--border"),
    mutedForeground: resolveColorVar("--muted-foreground"),
    chart1: resolveColorVar("--chart-1"),
    chart2: resolveColorVar("--chart-2"),
    chart3: resolveColorVar("--chart-3"),
    chart4: resolveColorVar("--chart-4"),
  }
}

export function buildLwcThemeOptions(colors: ResolvedColors): DeepPartial<ChartOptions> {
  return {
    layout: {
      background: { type: ColorType.Solid, color: colors.background },
      textColor: colors.foreground,
      fontFamily: "Geist, Geist Fallback, ui-sans-serif, system-ui, sans-serif",
      fontSize: 10,
    },
    grid: {
      vertLines: { visible: false },
      horzLines: { visible: true, color: colors.border, style: 1 },
    },
    crosshair: {
      mode: 1,
      vertLine: { color: colors.mutedForeground, width: 1, style: 2, labelBackgroundColor: colors.background },
      horzLine: { color: colors.mutedForeground, width: 1, style: 2, labelBackgroundColor: colors.background },
    },
    timeScale: {
      borderColor: colors.border,
    },
    rightPriceScale: {
      borderColor: colors.border,
    },
  }
}
