import { motion } from 'framer-motion'
import type { LiveInspection } from '../types/api'
import { RiskBadge, VerdictBadge } from './Badge'

/**
 * One part in the live feed, laid out like the paper traveller card that
 * physically follows a part through a shop: identity on the left, the stamped
 * verdict on the right, the reason underneath.
 */
export function TravelCard({ item, index }: { item: LiveInspection; index: number }) {
  const fail = item.predicted_defect === 1
  const driver = item.top_factors?.find((f) => f.direction === 'INCREASES_RISK')

  return (
    <motion.article
      layout
      initial={{ opacity: 0, x: -22, scaleY: 0.86 }}
      animate={{ opacity: 1, x: 0, scaleY: 1 }}
      exit={{ opacity: 0, x: 22 }}
      transition={{ duration: 0.34, ease: [0.16, 1, 0.3, 1], delay: Math.min(index * 0.012, 0.1) }}
      style={{
        position: 'relative',
        padding: '10px 12px 10px 15px',
        background: fail ? 'rgba(216,65,47,.06)' : 'var(--oxide-700)',
        border: '1px solid var(--edge-hairline)',
        borderLeft: `3px solid ${fail ? 'var(--hazard)' : 'var(--enamel)'}`,
        borderRadius: 2,
      }}
    >
      <div className="row row--between" style={{ alignItems: 'flex-start' }}>
        <div className="col" style={{ gap: 3 }}>
          <span className="data" style={{ fontSize: 'var(--step--1)', color: 'var(--chalk)' }}>
            {item.machine_id}
            <span className="muted"> · </span>
            {item.product_code}
          </span>
          <span className="muted" style={{ fontSize: 'var(--step--2)' }}>
            {item.record_id}
          </span>
        </div>

        <div className="col" style={{ gap: 4, alignItems: 'flex-end' }}>
          <VerdictBadge verdict={fail ? 'FAIL' : 'PASS'} stamped />
          <span
            className="data"
            style={{
              fontSize: 'var(--step--1)',
              color: fail ? 'var(--hazard-bright)' : 'var(--graphite)',
            }}
          >
            {(item.defect_probability * 100).toFixed(1)}%
          </span>
        </div>
      </div>

      {/* risk bar */}
      <div
        style={{
          height: 2,
          marginTop: 8,
          background: 'var(--oxide-900)',
          borderRadius: 1,
          overflow: 'hidden',
        }}
      >
        <motion.div
          initial={{ width: 0 }}
          animate={{ width: `${item.defect_probability * 100}%` }}
          transition={{ duration: 0.6, ease: [0.16, 1, 0.3, 1] }}
          style={{ height: '100%', background: fail ? 'var(--hazard)' : 'var(--enamel)' }}
        />
      </div>

      {fail && driver && (
        <motion.p
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ delay: 0.22 }}
          style={{ marginTop: 8, fontSize: 'var(--step--2)', color: 'var(--chalk-dim)' }}
        >
          <span className="eyebrow" style={{ fontSize: 9, marginRight: 6 }}>
            driver
          </span>
          {driver.feature}
        </motion.p>
      )}
    </motion.article>
  )
}
