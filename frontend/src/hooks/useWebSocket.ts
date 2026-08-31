import { useEffect, useRef, useState } from 'react'
import type { WSEnvelope } from '../types/api'

type Channel = 'inspections' | 'machines' | 'alerts'
export type ConnState = 'connecting' | 'open' | 'closed'

function url(channel: Channel): string {
  const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
  return `${proto}//${window.location.host}/ws/${channel}`
}

/**
 * Subscribes to one live channel with exponential-backoff reconnect.
 *
 * The handler is held in a ref so a re-render never tears down the socket —
 * on a shop-floor display this component stays mounted for an entire shift.
 */
export function useWebSocket<T = Record<string, unknown>>(
  channel: Channel,
  onFrame: (frame: WSEnvelope<T>) => void,
  enabled = true,
): ConnState {
  const [state, setState] = useState<ConnState>('connecting')
  const handler = useRef(onFrame)
  handler.current = onFrame

  useEffect(() => {
    if (!enabled) return
    let socket: WebSocket | null = null
    let retry = 0
    let timer: number | undefined
    let disposed = false

    const connect = () => {
      if (disposed) return
      setState('connecting')
      socket = new WebSocket(url(channel))

      socket.onopen = () => {
        retry = 0
        setState('open')
      }

      socket.onmessage = (evt) => {
        try {
          handler.current(JSON.parse(evt.data) as WSEnvelope<T>)
        } catch {
          /* ignore malformed frames rather than killing the socket */
        }
      }

      socket.onclose = () => {
        setState('closed')
        if (disposed) return
        const delay = Math.min(1000 * 2 ** retry, 15000)
        retry += 1
        timer = window.setTimeout(connect, delay)
      }

      socket.onerror = () => socket?.close()
    }

    connect()
    return () => {
      disposed = true
      if (timer) window.clearTimeout(timer)
      socket?.close()
    }
  }, [channel, enabled])

  return state
}
