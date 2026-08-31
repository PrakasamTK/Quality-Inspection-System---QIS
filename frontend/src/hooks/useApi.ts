import { useCallback, useEffect, useRef, useState } from 'react'

interface State<T> {
  data: T | null
  loading: boolean
  error: string | null
}

/**
 * Fetch-on-mount with optional polling.
 *
 * Polling is the fallback path: anything the WebSocket already pushes should
 * NOT be polled. Reserve this for slower aggregates (analytics windows, model
 * metrics) where a 15-30s refresh is plenty.
 */
export function useApi<T>(
  fetcher: () => Promise<T>,
  deps: unknown[] = [],
  pollMs = 0,
): State<T> & { refetch: () => void } {
  const [state, setState] = useState<State<T>>({ data: null, loading: true, error: null })
  const alive = useRef(true)
  const fetcherRef = useRef(fetcher)
  fetcherRef.current = fetcher

  const run = useCallback(async (quiet = false) => {
    if (!quiet) setState((s) => ({ ...s, loading: true }))
    try {
      const data = await fetcherRef.current()
      if (alive.current) setState({ data, loading: false, error: null })
    } catch (err) {
      if (alive.current) {
        setState({
          data: null,
          loading: false,
          error: err instanceof Error ? err.message : 'Could not reach the API',
        })
      }
    }
  }, [])

  useEffect(() => {
    alive.current = true
    run()
    let timer: number | undefined
    if (pollMs > 0) timer = window.setInterval(() => run(true), pollMs)
    return () => {
      alive.current = false
      if (timer) window.clearInterval(timer)
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps)

  return { ...state, refetch: () => run(true) }
}
