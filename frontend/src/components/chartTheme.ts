/** Shared ECharts styling so every chart reads as part of the same panel. */

export const PALETTE = {
  amber: '#f2a11b',
  amberDim: '#b9781a',
  enamel: '#6e9b7e',
  enamelBright: '#8fc09f',
  hazard: '#d8412f',
  hazardBright: '#f2604d',
  brass: '#c9a227',
  chalk: '#ede4d8',
  graphite: '#9a8e80',
  edge: '#3a312a',
  oxide: '#12100e',
  panel: '#211b16',
}

export const SERIES_COLORS = [
  PALETTE.amber,
  PALETTE.enamel,
  PALETTE.brass,
  PALETTE.hazard,
  PALETTE.graphite,
  PALETTE.enamelBright,
]

const FONT_DATA = "'IBM Plex Mono', monospace"
const FONT_UI = "'IBM Plex Sans', sans-serif"

export function baseOption(overrides: Record<string, any> = {}) {
  return {
    animation: true,
    animationDuration: 760,
    animationEasing: 'cubicOut',
    animationDelay: (idx: number) => idx * 12,
    color: SERIES_COLORS,
    textStyle: { color: PALETTE.graphite, fontFamily: FONT_UI, fontSize: 11 },
    grid: { left: 46, right: 18, top: 26, bottom: 34, containLabel: false },
    tooltip: {
      trigger: 'axis',
      backgroundColor: '#1f1a15',
      borderColor: PALETTE.edge,
      borderWidth: 1,
      padding: [8, 11],
      textStyle: { color: PALETTE.chalk, fontFamily: FONT_DATA, fontSize: 11 },
      axisPointer: { lineStyle: { color: PALETTE.edge } },
    },
    ...overrides,
  }
}

export function axis(name?: string, extra: Record<string, any> = {}) {
  return {
    name,
    nameTextStyle: { color: PALETTE.graphite, fontSize: 10, fontFamily: FONT_UI },
    axisLine: { lineStyle: { color: PALETTE.edge } },
    axisTick: { lineStyle: { color: PALETTE.edge } },
    axisLabel: { color: PALETTE.graphite, fontFamily: FONT_DATA, fontSize: 10 },
    splitLine: { lineStyle: { color: 'rgba(237,228,216,0.05)' } },
    ...extra,
  }
}

/** Trims an ISO-ish bucket label down to something readable on a small axis. */
export function shortBucket(b: string): string {
  if (b.length >= 13) return b.slice(5, 13).replace(' ', ' ')
  return b.slice(5)
}
