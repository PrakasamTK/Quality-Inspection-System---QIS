import type { RiskBand, Verdict } from '../types/api'

export function RiskBadge({ band }: { band: RiskBand }) {
  return <span className={`badge badge--${band.toLowerCase()}`}>{band}</span>
}

export function VerdictBadge({ verdict, stamped = false }: { verdict: Verdict; stamped?: boolean }) {
  return (
    <span
      className={`badge badge--${verdict === 'FAIL' ? 'fail' : 'pass'}${stamped ? ' stamp' : ''}`}
    >
      {verdict}
    </span>
  )
}

export function StatusBadge({ status }: { status: string }) {
  const tone =
    status === 'RUNNING' ? 'pass' : status === 'FAULT' ? 'fail' : status === 'MAINTENANCE' ? 'high' : 'muted'
  return <span className={`badge badge--${tone}`}>{status}</span>
}

export function ConnDot({ state }: { state: 'connecting' | 'open' | 'closed' }) {
  const colour =
    state === 'open' ? 'var(--enamel)' : state === 'connecting' ? 'var(--amber)' : 'var(--hazard)'
  return (
    <span
      title={`Live feed ${state}`}
      style={{
        width: 7,
        height: 7,
        borderRadius: '50%',
        background: colour,
        boxShadow: `0 0 8px ${colour}`,
        animation: state === 'open' ? 'qis-lamp-pulse 2.4s ease-in-out infinite' : undefined,
      }}
    />
  )
}
