import { motion } from 'framer-motion'
import type { MachineHealth, MachineTick } from '../types/api'
import { AndonStack } from './AndonStack'
import { StatusBadge } from './Badge'

interface Props {
  health: MachineHealth
  tick?: MachineTick
  onSelect?: (id: string) => void
  selected?: boolean
  delay?: number
}

/** One machine, drawn as the equipment plate riveted to its own enclosure. */
export function MachineTile({ health, tick, onSelect, selected, delay = 0 }: Props) {
  const wear = tick?.tool_wear_pct ?? health.tool_wear_pct
  const andon =
    health.status === 'FAULT' || health.health_score < 45
      ? 'stop'
      : health.health_score < 72
        ? 'caution'
        : 'run'

  const scoreColour =
    health.health_score >= 80
      ? 'var(--enamel-bright)'
      : health.health_score >= 60
        ? 'var(--band-elevated)'
        : health.health_score >= 40
          ? 'var(--amber)'
          : 'var(--hazard-bright)'

  return (
    <motion.button
      type="button"
      onClick={() => onSelect?.(health.machine_id)}
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.4, delay, ease: [0.16, 1, 0.3, 1] }}
      whileHover={{ y: -3 }}
      whileTap={{ y: 0 }}
      className="panel texture-brushed"
      style={{
        display: 'block',
        width: '100%',
        textAlign: 'left',
        padding: '12px 13px',
        cursor: onSelect ? 'pointer' : 'default',
        borderColor: selected ? 'var(--amber-dim)' : undefined,
        boxShadow: selected ? '0 0 0 1px var(--amber-dim), var(--lift-2)' : undefined,
      }}
    >
      <div className="row" style={{ alignItems: 'flex-start', gap: 12 }}>
        <AndonStack state={andon} compact />

        <div className="col" style={{ gap: 7, flex: 1, minWidth: 0 }}>
          <div className="row row--between">
            <span className="title" style={{ fontSize: 'var(--step-1)' }}>
              {health.machine_id}
            </span>
            <StatusBadge status={health.status} />
          </div>

          <span className="eyebrow" style={{ fontSize: 9 }}>
            {health.machine_type.replace('_', ' ')} · {health.line}
          </span>

          {/* health bar */}
          <div className="col" style={{ gap: 4 }}>
            <div className="row row--between">
              <span className="eyebrow" style={{ fontSize: 9 }}>
                health
              </span>
              <span className="data" style={{ fontSize: 'var(--step--1)', color: scoreColour }}>
                {health.health_score.toFixed(0)}
              </span>
            </div>
            <div style={{ height: 4, background: 'var(--oxide-900)', boxShadow: 'var(--inset)' }}>
              <motion.div
                initial={{ width: 0 }}
                animate={{ width: `${health.health_score}%` }}
                transition={{ duration: 0.8, delay: delay + 0.1, ease: [0.16, 1, 0.3, 1] }}
                style={{ height: '100%', background: scoreColour }}
              />
            </div>
          </div>

          {/* tool wear */}
          <div className="col" style={{ gap: 4 }}>
            <div className="row row--between">
              <span className="eyebrow" style={{ fontSize: 9 }}>
                tool wear
              </span>
              <span
                className="data"
                style={{
                  fontSize: 'var(--step--1)',
                  color: wear > 90 ? 'var(--hazard-bright)' : 'var(--graphite)',
                }}
              >
                {wear.toFixed(0)}%
              </span>
            </div>
            <div style={{ height: 4, background: 'var(--oxide-900)', boxShadow: 'var(--inset)' }}>
              <motion.div
                animate={{ width: `${Math.min(wear, 100)}%` }}
                transition={{ duration: 0.5, ease: 'easeOut' }}
                style={{
                  height: '100%',
                  background: wear > 90 ? 'var(--hazard)' : 'var(--amber-dim)',
                }}
              />
            </div>
          </div>

          <div className="row row--between" style={{ fontSize: 'var(--step--2)' }}>
            <span className="muted">
              {health.defects_24h}/{health.inspected_24h} flagged
            </span>
            {health.open_alerts > 0 && (
              <span className="badge badge--fail" style={{ padding: '1px 6px' }}>
                {health.open_alerts} alert{health.open_alerts > 1 ? 's' : ''}
              </span>
            )}
          </div>
        </div>
      </div>
    </motion.button>
  )
}
