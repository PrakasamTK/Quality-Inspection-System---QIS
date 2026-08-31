import { motion } from 'framer-motion'

export type AndonState = 'run' | 'caution' | 'stop'

const LAMPS: { key: AndonState; color: string; glow: string; label: string }[] = [
  { key: 'stop', color: 'var(--hazard)', glow: 'var(--hazard-glow)', label: 'Stop' },
  { key: 'caution', color: 'var(--amber)', glow: 'var(--amber-glow)', label: 'Caution' },
  { key: 'run', color: 'var(--enamel)', glow: 'var(--enamel-glow)', label: 'Run' },
]

/**
 * The signature element: a real andon stack light.
 *
 * On a shop floor this is the one object everybody already knows how to read
 * from across the building. Reusing it here means the dashboard's most
 * important state needs no legend at all.
 */
export function AndonStack({ state, compact = false }: { state: AndonState; compact?: boolean }) {
  const size = compact ? 13 : 19

  return (
    <div
      className="col"
      style={{ gap: compact ? 4 : 6, alignItems: 'center' }}
      role="img"
      aria-label={`Line status: ${LAMPS.find((l) => l.key === state)?.label}`}
    >
      {LAMPS.map((lamp) => {
        const on = lamp.key === state
        return (
          <motion.span
            key={lamp.key}
            title={lamp.label}
            animate={
              on && lamp.key === 'stop'
                ? { boxShadow: [`0 0 6px ${lamp.glow}`, `0 0 20px ${lamp.glow}`, `0 0 6px ${lamp.glow}`] }
                : {}
            }
            transition={{ duration: 1.1, repeat: Infinity, ease: 'easeInOut' }}
            style={{
              width: size,
              height: size,
              borderRadius: '50%',
              background: on
                ? `radial-gradient(circle at 34% 30%, #fff5, ${lamp.color})`
                : 'var(--oxide-900)',
              border: `1px solid ${on ? lamp.color : 'var(--edge)'}`,
              boxShadow: on ? `0 0 12px ${lamp.glow}` : 'inset 0 2px 5px rgba(0,0,0,.7)',
              transition: 'background 260ms, border-color 260ms, box-shadow 260ms',
            }}
          />
        )
      })}
      {!compact && (
        <span
          className="eyebrow"
          style={{ writingMode: 'vertical-rl', fontSize: 9, letterSpacing: '0.28em', marginTop: 4 }}
        >
          Andon
        </span>
      )}
    </div>
  )
}

/** Maps a defect rate and open-alert count onto the three lamps. */
export function andonState(defectRate: number, criticalAlerts: number): AndonState {
  if (criticalAlerts > 0 || defectRate >= 0.12) return 'stop'
  if (defectRate >= 0.06) return 'caution'
  return 'run'
}
