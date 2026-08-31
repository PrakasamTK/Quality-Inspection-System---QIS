import { motion } from 'framer-motion'
import { NavLink, useLocation } from 'react-router-dom'
import type { ReactNode } from 'react'
import type { ConnState } from '../hooks/useWebSocket'
import { AndonStack, type AndonState } from './AndonStack'
import { ConnDot } from './Badge'

const ROUTES = [
  { to: '/', label: 'Floor', hint: 'Live production' },
  { to: '/inspections', label: 'Parts', hint: 'Inspection history' },
  { to: '/machines', label: 'Machines', hint: 'Fleet health' },
  { to: '/analytics', label: 'Quality', hint: 'Trends & SPC' },
  { to: '/model', label: 'Model', hint: 'How it decides' },
]

interface Props {
  children: ReactNode
  andon: AndonState
  connection: Record<string, ConnState>
  clock: string
}

export function Shell({ children, andon, connection, clock }: Props) {
  const location = useLocation()
  const worst: ConnState = Object.values(connection).includes('closed')
    ? 'closed'
    : Object.values(connection).includes('connecting')
      ? 'connecting'
      : 'open'

  return (
    <div style={{ position: 'relative', zIndex: 1, display: 'flex', height: '100%' }}>
      {/* -------------------------------------------------- rail */}
      <aside
        style={{
          width: 'var(--rail-w)',
          flexShrink: 0,
          display: 'flex',
          flexDirection: 'column',
          background: 'linear-gradient(180deg, var(--panel) 0%, var(--oxide-800) 100%)',
          borderRight: '1px solid var(--edge)',
        }}
      >
        <div
          className="row"
          style={{ gap: 12, padding: '18px 16px 16px', borderBottom: '1px solid var(--edge-hairline)' }}
        >
          <AndonStack state={andon} compact />
          <div className="col" style={{ gap: 1 }}>
            <span className="title" style={{ fontSize: 'var(--step-2)', color: 'var(--amber)' }}>
              QIS
            </span>
            <span className="eyebrow" style={{ fontSize: 8.5, letterSpacing: '0.19em' }}>
              Inspection Floor
            </span>
          </div>
        </div>

        <nav className="col" style={{ gap: 2, padding: '14px 10px', flex: 1 }}>
          {ROUTES.map((r) => (
            <NavLink key={r.to} to={r.to} end={r.to === '/'} style={{ display: 'block' }}>
              {({ isActive }) => (
                <div
                  style={{
                    position: 'relative',
                    padding: '9px 12px',
                    borderRadius: 2,
                    background: isActive ? 'rgba(242,161,27,.08)' : 'transparent',
                    transition: 'background 180ms var(--ease-out)',
                  }}
                >
                  {isActive && (
                    <motion.span
                      layoutId="rail-marker"
                      transition={{ type: 'spring', stiffness: 420, damping: 34 }}
                      style={{
                        position: 'absolute',
                        left: 0,
                        top: 6,
                        bottom: 6,
                        width: 2,
                        background: 'var(--amber)',
                        boxShadow: '0 0 9px var(--amber-glow)',
                      }}
                    />
                  )}
                  <div className="col" style={{ gap: 1 }}>
                    <span
                      className="title"
                      style={{
                        fontSize: 'var(--step-1)',
                        color: isActive ? 'var(--chalk)' : 'var(--graphite)',
                        transition: 'color 180ms',
                      }}
                    >
                      {r.label}
                    </span>
                    <span className="eyebrow" style={{ fontSize: 8.5, letterSpacing: '0.14em' }}>
                      {r.hint}
                    </span>
                  </div>
                </div>
              )}
            </NavLink>
          ))}
        </nav>

        <div
          className="col"
          style={{ gap: 8, padding: '14px 16px', borderTop: '1px solid var(--edge-hairline)' }}
        >
          <div className="row" style={{ gap: 8 }}>
            <ConnDot state={worst} />
            <span className="eyebrow" style={{ fontSize: 9 }}>
              {worst === 'open' ? 'Live feed on' : worst === 'connecting' ? 'Reconnecting' : 'Feed lost'}
            </span>
          </div>
          <span className="data" style={{ fontSize: 'var(--step--1)', color: 'var(--graphite)' }}>
            {clock}
          </span>
        </div>
      </aside>

      {/* -------------------------------------------------- content */}
      <main style={{ flex: 1, overflowY: 'auto', overflowX: 'hidden' }}>
        <motion.div
          key={location.pathname}
          initial={{ opacity: 0, y: 12 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.36, ease: [0.16, 1, 0.3, 1] }}
          style={{ padding: 'var(--sp-5)', minHeight: '100%' }}
        >
          {children}
        </motion.div>
      </main>
    </div>
  )
}
