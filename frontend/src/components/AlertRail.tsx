import { AnimatePresence, motion } from 'framer-motion'
import { useEffect } from 'react'
import type { Alert } from '../types/api'

interface Props {
  alerts: Alert[]
  onDismiss: (id: string) => void
}

/** Transient alert toasts. Critical ones shake once on arrival. */
export function AlertRail({ alerts, onDismiss }: Props) {
  useEffect(() => {
    if (!alerts.length) return
    const timers = alerts.map((a) =>
      window.setTimeout(() => onDismiss(a.alert_id), a.severity === 'CRITICAL' ? 12000 : 7000),
    )
    return () => timers.forEach(window.clearTimeout)
  }, [alerts, onDismiss])

  return (
    <div
      style={{
        position: 'fixed',
        right: 20,
        bottom: 20,
        zIndex: 60,
        display: 'flex',
        flexDirection: 'column',
        gap: 9,
        width: 344,
        maxWidth: 'calc(100vw - 40px)',
        pointerEvents: 'none',
      }}
    >
      <AnimatePresence initial={false}>
        {alerts.slice(0, 4).map((a) => {
          const critical = a.severity === 'CRITICAL'
          return (
            <motion.div
              key={a.alert_id}
              layout
              initial={{ opacity: 0, x: 60, scale: 0.94 }}
              animate={{ opacity: 1, x: 0, scale: 1 }}
              exit={{ opacity: 0, x: 60, scale: 0.94 }}
              transition={{ duration: 0.32, ease: [0.16, 1, 0.3, 1] }}
              className={critical ? 'panel shake' : 'panel'}
              style={{
                pointerEvents: 'auto',
                padding: '11px 13px',
                borderLeft: `3px solid ${critical ? 'var(--hazard)' : 'var(--amber)'}`,
                boxShadow: `var(--lift-2), 0 0 22px ${critical ? 'var(--hazard-glow)' : 'var(--amber-glow)'}`,
              }}
            >
              <div className="row row--between" style={{ marginBottom: 5 }}>
                <span className="eyebrow" style={{ color: critical ? 'var(--hazard-bright)' : 'var(--amber)' }}>
                  {a.kind.replace(/_/g, ' ')}
                </span>
                <button
                  onClick={() => onDismiss(a.alert_id)}
                  className="muted"
                  aria-label="Dismiss alert"
                  style={{ fontSize: 15, lineHeight: 1 }}
                >
                  ×
                </button>
              </div>
              <p style={{ fontSize: 'var(--step--1)', color: 'var(--chalk-dim)' }}>{a.message}</p>
              <span className="data muted" style={{ fontSize: 'var(--step--2)' }}>
                {a.machine_id}
              </span>
            </motion.div>
          )
        })}
      </AnimatePresence>
    </div>
  )
}
