import { Suspense, lazy, useEffect, useMemo, useState } from 'react'
import { Route, Routes } from 'react-router-dom'
import { getKpis } from './api/endpoints'
import { AlertRail } from './components/AlertRail'
import { andonState } from './components/AndonStack'
import { Shell } from './components/Shell'
import { useApi } from './hooks/useApi'
import { useLiveFeed } from './hooks/useLiveFeed'
import { Loading } from './components/States'
import { LiveFloor } from './pages/LiveFloor'

// The floor view is the default and stays in the main bundle. The rest are
// split out: Model Insights alone pulls in Chart.js, and an operator standing
// at the line never opens it.
const Inspections = lazy(() => import('./pages/Inspections').then((m) => ({ default: m.Inspections })))
const Machines = lazy(() => import('./pages/Machines').then((m) => ({ default: m.Machines })))
const Analytics = lazy(() => import('./pages/Analytics').then((m) => ({ default: m.Analytics })))
const ModelInsights = lazy(() => import('./pages/ModelInsights').then((m) => ({ default: m.ModelInsights })))

export default function App() {
  const { feed, ticks, alerts, kpiPulse, dismissAlert, connection } = useLiveFeed(true)
  const kpis = useApi(() => getKpis(24), [kpiPulse], 30000)
  const [clock, setClock] = useState(() => new Date().toLocaleTimeString())

  useEffect(() => {
    const t = window.setInterval(() => setClock(new Date().toLocaleTimeString()), 1000)
    return () => window.clearInterval(t)
  }, [])

  const andon = useMemo(() => {
    const rate = kpis.data?.predicted_defect_rate ?? 0
    const critical = alerts.filter((a) => a.severity === 'CRITICAL').length
    return andonState(rate, critical)
  }, [kpis.data, alerts])

  return (
    <>
      <Shell andon={andon} connection={connection} clock={clock}>
        <Suspense fallback={<Loading label="Opening the panel" />}>
          <Routes>
            <Route path="/" element={<LiveFloor feed={feed} ticks={ticks} kpiPulse={kpiPulse} />} />
            <Route path="/inspections" element={<Inspections />} />
            <Route path="/machines" element={<Machines ticks={ticks} />} />
            <Route path="/analytics" element={<Analytics />} />
            <Route path="/model" element={<ModelInsights />} />
          </Routes>
        </Suspense>
      </Shell>
      <AlertRail alerts={alerts} onDismiss={dismissAlert} />
    </>
  )
}
