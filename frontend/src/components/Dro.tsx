import { useCountUp } from '../hooks/useCountUp'

interface Props {
  label: string
  value: number
  unit?: string
  decimals?: number
  tone?: 'amber' | 'enamel' | 'hazard' | 'chalk'
  wide?: boolean
}

const TONES: Record<string, string> = {
  amber: 'var(--amber)',
  enamel: 'var(--enamel-bright)',
  hazard: 'var(--hazard-bright)',
  chalk: 'var(--chalk)',
}

/**
 * A digital readout cell, styled after the DRO on a manual mill: recessed
 * window, amber digits, faint scanlines. Values roll instead of snapping.
 */
export function Dro({ label, value, unit, decimals = 0, tone = 'amber', wide = false }: Props) {
  const animated = useCountUp(value)
  const shown = animated.toFixed(decimals)
  const colour = TONES[tone]

  return (
    <div
      className="col"
      style={{ gap: 5, minWidth: wide ? 132 : 92 }}
    >
      <span className="eyebrow" style={{ fontSize: 9, letterSpacing: '0.2em' }}>
        {label}
      </span>
      <div
        className="texture-scanline"
        style={{
          position: 'relative',
          padding: '7px 11px',
          background: 'var(--oxide-900)',
          border: '1px solid var(--edge)',
          borderRadius: 2,
          boxShadow: 'var(--inset)',
          overflow: 'hidden',
        }}
      >
        <span
          className="data flicker"
          style={{
            display: 'block',
            fontSize: wide ? 'var(--step-3)' : 'var(--step-2)',
            fontWeight: 600,
            lineHeight: 1.05,
            color: colour,
            textShadow: `0 0 14px ${colour}55`,
          }}
        >
          {shown}
          {unit && (
            <span style={{ fontSize: '0.5em', marginLeft: 4, opacity: 0.75 }}>{unit}</span>
          )}
        </span>
      </div>
    </div>
  )
}
