import { ColorType, type DeepPartial, type ChartOptions } from "lightweight-charts"

/**
 * Force any CSS color into rgb()/rgba() that lightweight-charts can parse.
 *
 * Modern browsers (Chrome 128+) can return lab()/oklch() from getComputedStyle,
 * which lightweight-charts cannot parse. The only reliable conversion path:
 * paint a 1×1 pixel on a canvas and read back the RGBA bytes.
 */
const _canvas = typeof document !== "undefined" ? document.createElement("canvas") : null
if (_canvas) { _canvas.width = 1; _canvas.height = 1 }

function toRgba(cssColor: string): string {
  if (!_canvas) return "rgb(128,128,128)"
  const ctx = _canvas.getContext("2d", { willReadFrequently: true })!
  ctx.clearRect(0, 0, 1, 1)
  ctx.fillStyle = cssColor
  ctx.fillRect(0, 0, 1, 1)
  const [r, g, b, a] = ctx.getImageData(0, 0, 1, 1).data
  if (a === 255) return `rgb(${r},${g},${b})`
  return `rgba(${r},${g},${b},${+(a / 255).toFixed(2)})`
}

/**
 * Resolve a CSS custom property to a lightweight-charts compatible color.
 * Steps:
 *  1. Read the raw var value from :root / .dark
 *  2. Paint it on a canvas pixel
 *  3. Read back guaranteed rgb()/rgba()
 */
function resolveVar(varName: string): string {
  const el = document.createElement("div")
  el.style.color = `var(${varName})`
  el.style.display = "none"
  document.body.appendChild(el)
  const computed = getComputedStyle(el).color // may be lab(), oklch(), rgb(), etc.
  el.remove()
  return toRgba(computed)
}

export interface LwcColors {
  background: string
  foreground: string
  border: string
  mutedForeground: string
  chart1: string
  chart2: string
  chart3: string
  chart4: string
}

export function resolveColors(): LwcColors {
  if (typeof window === "undefined") {
    return {
      background: "#252525",
      foreground: "#fbfbfb",
      border: "rgba(255,255,255,0.1)",
      mutedForeground: "#b3b3b3",
      chart1: "#2962FF",
      chart2: "#26a69a",
      chart3: "#ef5350",
      chart4: "#ab47bc",
    }
  }

  return {
    background: resolveVar("--background"),
    foreground: resolveVar("--foreground"),
    border: resolveVar("--border"),
    mutedForeground: resolveVar("--muted-foreground"),
    chart1: resolveVar("--chart-1"),
    chart2: resolveVar("--chart-2"),
    chart3: resolveVar("--chart-3"),
    chart4: resolveVar("--chart-4"),
  }
}

export function buildLwcThemeOptions(c: LwcColors): DeepPartial<ChartOptions> {
  return {
    layout: {
      background: { type: ColorType.Solid, color: c.background },
      textColor: c.foreground,
      fontFamily: "Geist, Geist Fallback, ui-sans-serif, system-ui, sans-serif",
      fontSize: 10,
    },
    grid: {
      vertLines: { visible: false },
      horzLines: { visible: true, color: c.border, style: 1 },
    },
    crosshair: {
      mode: 1,
      vertLine: { color: c.mutedForeground, width: 1, style: 2, labelBackgroundColor: c.background },
      horzLine: { color: c.mutedForeground, width: 1, style: 2, labelBackgroundColor: c.background },
    },
    timeScale: {
      borderColor: c.border,
    },
    rightPriceScale: {
      borderColor: c.border,
    },
  }
}
