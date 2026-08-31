import { motion } from 'framer-motion'

/** A spinning chuck, not a generic spinner. */
export function Loading({ label = 'Reading the line' }: { label?: string }) {
  return (
    <div
      className="col"
      style={{ alignItems: 'center', justifyContent: 'center', gap: 14, padding: '46px 0' }}
    >
      <svg width="34" height="34" viewBox="0 0 34 34" style={{ animation: 'qis-spin 1.5s linear infinite' }}>
        <circle cx="17" cy="17" r="13" fill="none" stroke="var(--edge)" strokeWidth="2" />
        {[0, 90, 180, 270].map((a) => (
          <rect
            key={a}
            x="15.5"
            y="1"
            width="3"
            height="6"
            fill="var(--amber)"
            transform={`rotate(${a} 17 17)`}
          />
        ))}
      </svg>
      <span className="eyebrow">{label}</span>
    </div>
  )
}

export function ErrorState({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      className="col"
      style={{ alignItems: 'center', gap: 12, padding: '40px 20px', textAlign: 'center' }}
    >
      <span className="eyebrow" style={{ color: 'var(--hazard-bright)' }}>
        Line data unavailable
      </span>
      <p className="muted" style={{ maxWidth: 380, fontSize: 'var(--step--1)' }}>
        {message}. Check that the API is running on port 8000.
      </p>
      {onRetry && (
        <button className="btn" onClick={onRetry}>
          Try again
        </button>
      )}
    </motion.div>
  )
}

export function Empty({ title, hint }: { title: string; hint?: string }) {
  return (
    <div className="col" style={{ alignItems: 'center', gap: 8, padding: '38px 20px', textAlign: 'center' }}>
      <span className="eyebrow">{title}</span>
      {hint && (
        <p className="muted" style={{ maxWidth: 340, fontSize: 'var(--step--1)' }}>
          {hint}
        </p>
      )}
    </div>
  )
}
