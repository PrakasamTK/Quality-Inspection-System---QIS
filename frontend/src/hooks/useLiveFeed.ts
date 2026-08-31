import { useCallback, useRef, useState } from 'react'
import type { LiveInspection, MachineTick, WSEnvelope, Alert } from '../types/api'
import { useWebSocket } from './useWebSocket'

const FEED_CAP = 60

/** Aggregates all three live channels into one piece of state. */
export function useLiveFeed(enabled = true) {
  const [feed, setFeed] = useState<LiveInspection[]>([])
  const [ticks, setTicks] = useState<Record<string, MachineTick>>({})
  const [alerts, setAlerts] = useState<Alert[]>([])
  const [kpiPulse, setKpiPulse] = useState(0)
  const seen = useRef(new Set<string>())

  const onInspection = useCallback((frame: WSEnvelope<LiveInspection>) => {
    if (frame.event !== 'inspection.created') return
    const item = frame.payload
    if (!item?.record_id || seen.current.has(item.record_id)) return
    seen.current.add(item.record_id)
    if (seen.current.size > 400) seen.current = new Set([item.record_id])
    setFeed((prev) => [item, ...prev].slice(0, FEED_CAP))
  }, [])

  const onMachine = useCallback((frame: WSEnvelope<any>) => {
    if (frame.event === 'machine.tick') {
      const t = frame.payload as MachineTick
      setTicks((prev) => ({ ...prev, [t.machine_id]: t }))
    } else if (frame.event === 'kpi.update') {
      setKpiPulse((n) => n + 1)
    }
  }, [])

  const onAlert = useCallback((frame: WSEnvelope<any>) => {
    if (frame.event !== 'alert.raised') return
    setAlerts((prev) => [frame.payload as Alert, ...prev].slice(0, 20))
  }, [])

  const inspectionsState = useWebSocket<LiveInspection>('inspections', onInspection, enabled)
  const machinesState = useWebSocket<any>('machines', onMachine, enabled)
  const alertsState = useWebSocket<any>('alerts', onAlert, enabled)

  const dismissAlert = useCallback((id: string) => {
    setAlerts((prev) => prev.filter((a) => a.alert_id !== id))
  }, [])

  return {
    feed,
    ticks,
    alerts,
    kpiPulse,
    dismissAlert,
    connection: {
      inspections: inspectionsState,
      machines: machinesState,
      alerts: alertsState,
    },
  }
}
