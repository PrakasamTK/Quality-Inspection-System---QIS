import { motion } from 'framer-motion'
import { useCountUp } from '../hooks/useCountUp'

interface Props {
  value: number
  threshold: number
  size?: number
}

const R = 54
const CIRC = Math.PI * R // half circle

/**
 * A 180° analogue dial, not a donut chart.
 *
 * Machine operators read swept needles faster than they read percentages, and
 * the red zone past the action limit is legible without looking at a number.
 */
export function RiskDial({ value, threshold, size = 190 }: Props) {
  const animated = useCountUp(value * 100)
  const angle = -90 + Math.min(Math.max(value, 0), 1) * 180
  const dangerStart = threshold * CIRC

  const colour =
    value >= 0.85
      ? 'var(--hazard)'
      : value >= 0.6
        ? 'var(--amber)'
        : value >= 0.3
          ? 'var(--band-elevated)'
          : 'var(--enamel)'

  return (
    <div style={{ width: size, margin: '0 auto' }}>
      <svg viewBox="0 0 140 82" width="100%" role="img" aria-label={`Risk ${(value * 100).toFixed(1)} percent`}>
        {/* track */}
        <path
          d="M 16 70 A 54 54 0 0 1 124 70"
          fill="none"
          stroke="var(--oxide-900)"
          strokeWidth="13"
          strokeLinecap="butt"
        />
        {/* action-limit zone */}
        <path
          d="M 16 70 A 54 54 0 0 1 124 70"
          fill="none"
          stroke="var(--hazard)"
          strokeWidth="13"
          strokeOpacity="0.22"
          strokeDasharray={`${CIRC - dangerStart} ${CIRC}`}
          strokeDashoffset={-dangerStart}
        />
        {/* value arc */}
        <motion.path
          d="M 16 70 A 54 54 0 0 1 124 70"
          fill="none"
          stroke={colour}
          strokeWidth="13"
          strokeLinecap="butt"
          initial={{ strokeDasharray: `0 ${CIRC}` }}
          animate={{ strokeDasharray: `${value * CIRC} ${CIRC}` }}
          transition={{ duration: 0.85, ease: [0.16, 1, 0.3, 1] }}
          style={{ filter: `drop-shadow(0 0 7px ${colour})` }}
        />
        {/* graduations every 10% */}
        {Array.from({ length: 11 }).map((_, i) => {
          const a = (-90 + i * 18) * (Math.PI / 180)
          const x1 = 70 + Math.sin(a) * 44
          const y1 = 70 - Math.cos(a) * 44
          const x2 = 70 + Math.sin(a) * 39
          const y2 = 70 - Math.cos(a) * 39
          return (
            <line
              key={i}
              x1={x1}
              y1={y1}
              x2={x2}
              y2={y2}
              stroke="var(--graphite-dim)"
              strokeWidth={i % 5 === 0 ? 1.4 : 0.7}
            />
          )
        })}
        {/* needle */}
        <motion.g
          initial={{ rotate: -90 }}
          animate={{ rotate: angle }}
          transition={{ type: 'spring', stiffness: 58, damping: 12 }}
          style={{ originX: '70px', originY: '70px' }}
        >
          <line x1="70" y1="70" x2="70" y2="26" stroke="var(--chalk)" strokeWidth="2" strokeLinecap="round" />
        </motion.g>
        <circle cx="70" cy="70" r="5" fill="var(--panel-raised)" stroke="var(--edge-bright)" />
      </svg>

      <div className="col" style={{ alignItems: 'center', gap: 2, marginTop: -6 }}>
        <span
          className="data"
          style={{ fontSize: 'var(--step-3)', fontWeight: 600, color: colour, lineHeight: 1 }}
        >
          {animated.toFixed(1)}
          <span style={{ fontSize: '0.45em', marginLeft: 3, opacity: 0.7 }}>%</span>
        </span>
        <span className="eyebrow" style={{ fontSize: 9 }}>
          action limit {(threshold * 100).toFixed(0)}%
        </span>
      </div>
    </div>
  )
}
