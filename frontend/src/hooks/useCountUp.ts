import { useEffect, useRef, useState } from 'react'

/**
 * Eases a number toward its target on every change.
 *
 * Used for the DRO readouts so live values roll rather than jump — a jumping
 * digit on a wall display is genuinely hard to read from a distance.
 */
export function useCountUp(target: number, duration = 620): number {
  const [value, setValue] = useState(0)
  const from = useRef(0)
  const raf = useRef<number>()

  useEffect(() => {
    const reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    if (reduce) {
      setValue(target)
      from.current = target
      return
    }

    const start = performance.now()
    const origin = from.current
    const delta = target - origin

    const tick = (now: number) => {
      const t = Math.min((now - start) / duration, 1)
      const eased = 1 - Math.pow(1 - t, 3)
      const next = origin + delta * eased
      setValue(next)
      if (t < 1) raf.current = requestAnimationFrame(tick)
      else from.current = target
    }

    raf.current = requestAnimationFrame(tick)
    return () => {
      if (raf.current) cancelAnimationFrame(raf.current)
      from.current = value
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [target, duration])

  return value
}
