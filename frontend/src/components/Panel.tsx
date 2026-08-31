import { motion } from 'framer-motion'
import type { ReactNode } from 'react'

interface Props {
  title?: string
  meta?: ReactNode
  children: ReactNode
  live?: boolean
  riveted?: boolean
  delay?: number
  bodyStyle?: React.CSSProperties
  style?: React.CSSProperties
}

/** The bolted-on plate every module sits inside. */
export function Panel({
  title,
  meta,
  children,
  live = false,
  riveted = false,
  delay = 0,
  bodyStyle,
  style,
}: Props) {
  return (
    <motion.section
      className={`panel${riveted ? ' panel--riveted' : ''} texture-brushed`}
      style={style}
      initial={{ opacity: 0, y: 14 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.44, delay, ease: [0.16, 1, 0.3, 1] }}
    >
      {live && <span className="live-rail" aria-hidden />}
      {(title || meta) && (
        <header className="panel__head">
          {title && <h2 className="eyebrow">{title}</h2>}
          {meta && <div className="row" style={{ gap: 10 }}>{meta}</div>}
        </header>
      )}
      <div className="panel__body" style={bodyStyle}>
        {children}
      </div>
    </motion.section>
  )
}
