import { motion } from 'framer-motion'
import type { ContributingFactor } from '../types/api'

/**
 * Signed contribution bars, diverging from a centre line.
 *
 * Deliberately not a generic bar chart: risk drivers push right in hazard red,
 * mitigating factors push left in enamel green, so the direction of each
 * influence is readable before any label is.
 */
export function ShapBars({ factors }: { factors: ContributingFactor[] }) {
  if (!factors?.length) return <p className="muted">No contributions available.</p>

  const max = Math.max(...factors.map((f) => Math.abs(f.contribution)), 0.0001)

  return (
    <div className="col" style={{ gap: 9 }}>
      {factors.map((f, i) => {
        const pct = (Math.abs(f.contribution) / max) * 50
        const up = f.direction === 'INCREASES_RISK'
        return (
          <div key={f.feature + i} className="col" style={{ gap: 4 }}>
            <div className="row row--between" style={{ fontSize: 'var(--step--2)' }}>
              <span style={{ color: 'var(--chalk-dim)' }}>{f.feature}</span>
              <span className="data" style={{ color: up ? 'var(--hazard-bright)' : 'var(--enamel-bright)' }}>
                {f.contribution > 0 ? '+' : ''}
                {f.contribution.toFixed(3)}
              </span>
            </div>

            <div
              style={{
                position: 'relative',
                height: 8,
                background: 'var(--oxide-900)',
                boxShadow: 'var(--inset)',
              }}
            >
              {/* centre line */}
              <span
                style={{
                  position: 'absolute',
                  left: '50%',
                  top: 0,
                  bottom: 0,
                  width: 1,
                  background: 'var(--edge-bright)',
                }}
              />
              <motion.span
                initial={{ width: 0 }}
                animate={{ width: `${pct}%` }}
                transition={{ duration: 0.55, delay: i * 0.06, ease: [0.16, 1, 0.3, 1] }}
                style={{
                  position: 'absolute',
                  top: 0,
                  bottom: 0,
                  left: up ? '50%' : undefined,
                  right: up ? undefined : '50%',
                  background: up ? 'var(--hazard)' : 'var(--enamel)',
                }}
              />
            </div>
          </div>
        )
      })}

      <div className="row" style={{ gap: 14, marginTop: 2, fontSize: 'var(--step--2)' }}>
        <span className="row" style={{ gap: 5 }}>
          <span style={{ width: 9, height: 9, background: 'var(--enamel)' }} /> reduces risk
        </span>
        <span className="row" style={{ gap: 5 }}>
          <span style={{ width: 9, height: 9, background: 'var(--hazard)' }} /> increases risk
        </span>
      </div>
    </div>
  )
}
