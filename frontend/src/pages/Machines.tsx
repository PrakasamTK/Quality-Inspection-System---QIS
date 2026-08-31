import ReactECharts from 'echarts-for-react'
import { AnimatePresence, motion } from 'framer-motion'
import { useMemo, useState } from 'react'
import { deleteMachine, getFleetHealth, getMachineTrend, setMachineStatus } from '../api/endpoints'
import { Dro } from '../components/Dro'
import { MachineForm } from '../components/MachineForm'
import { MachineTile } from '../components/MachineTile'
import { Panel } from '../components/Panel'
import { Empty, ErrorState, Loading } from '../components/States'
import { axis, baseOption, PALETTE, shortBucket } from '../components/chartTheme'
import { useApi } from '../hooks/useApi'
import type { MachineTick } from '../types/api'

const STATUSES = ['RUNNING', 'IDLE', 'MAINTENANCE', 'FAULT'] as const

export function Machines({ ticks }: { ticks: Record<string, MachineTick> }) {
  const [selected, setSelected] = useState<string | null>(null)
  const fleet = useApi(() => getFleetHealth(24), [], 15000)
  const trend = useApi(
    () => (selected ? getMachineTrend(selected, 48) : Promise.resolve([])),
    [selected],
  )

  const byLine = useMemo(() => {
    const groups: Record<string, typeof fleet.data> = {}
    for (const m of fleet.data ?? []) {
      groups[m.line] = [...(groups[m.line] ?? []), m]
    }
    return groups
  }, [fleet.data])

  const trendOption = useMemo(
    () =>
      baseOption({
        grid: { left: 46, right: 16, top: 20, bottom: 30 },
        xAxis: axis(undefined, {
          type: 'category',
          data: (trend.data ?? []).map((p) => shortBucket(p.bucket)),
          boundaryGap: false,
        }),
        yAxis: axis(undefined, {
          type: 'value',
          axisLabel: {
            color: PALETTE.graphite,
            fontFamily: "'IBM Plex Mono', monospace",
            fontSize: 10,
            formatter: (v: number) => `${(v * 100).toFixed(0)}%`,
          },
        }),
        series: [
          {
            name: 'Flagged rate',
            type: 'line',
            smooth: 0.35,
            symbol: 'circle',
            symbolSize: 5,
            data: (trend.data ?? []).map((p) => p.defect_rate),
            lineStyle: { width: 2, color: PALETTE.hazard },
            itemStyle: { color: PALETTE.hazard },
          },
          {
            name: 'Mean risk',
            type: 'line',
            smooth: 0.35,
            symbol: 'none',
            data: (trend.data ?? []).map((p) => p.mean_risk),
            lineStyle: { width: 1.4, color: PALETTE.amber, type: 'dashed' },
          },
        ],
      }),
    [trend.data],
  )

  if (fleet.loading && !fleet.data) return <Loading label="Polling the fleet" />
  if (fleet.error) return <ErrorState message={fleet.error} onRetry={fleet.refetch} />

  if ((fleet.data ?? []).length === 0) {
    return (
      <Panel title="Machine fleet">
        <Empty
          title="No machines registered yet"
          hint="Add the machines you actually run. The model scores on machine properties, not machine identity, so anything you register here can be scored immediately."
        />
        <div style={{ maxWidth: 760, margin: '0 auto' }}>
          <MachineForm onCreated={fleet.refetch} />
        </div>
      </Panel>
    )
  }

  const focus = fleet.data?.find((m) => m.machine_id === selected)
  const worst = [...(fleet.data ?? [])].sort((a, b) => a.health_score - b.health_score)[0]

  return (
    <div className="col" style={{ gap: 'var(--sp-5)' }}>
      <Panel title="Fleet summary" live>
        <div className="row" style={{ gap: 26, flexWrap: 'wrap' }}>
          <Dro
            label="Machines running"
            value={(fleet.data ?? []).filter((m) => m.status === 'RUNNING').length}
            tone="enamel"
          />
          <Dro
            label="Mean health"
            value={
              (fleet.data ?? []).reduce((s, m) => s + m.health_score, 0) /
              Math.max((fleet.data ?? []).length, 1)
            }
            decimals={1}
          />
          <Dro
            label="Open alerts"
            value={(fleet.data ?? []).reduce((s, m) => s + m.open_alerts, 0)}
            tone="hazard"
          />
          {worst && (
            <div className="col" style={{ gap: 5, justifyContent: 'flex-end' }}>
              <span className="eyebrow" style={{ fontSize: 9 }}>
                Needs attention first
              </span>
              <span className="title" style={{ fontSize: 'var(--step-2)', color: 'var(--amber)' }}>
                {worst.machine_id}
              </span>
              <span className="muted" style={{ fontSize: 'var(--step--2)' }}>
                {worst.recommendation}
              </span>
            </div>
          )}
        </div>

        <div className="hairline" style={{ margin: '18px 0 14px' }} />
        <MachineForm onCreated={fleet.refetch} />
      </Panel>

      {Object.entries(byLine).map(([line, machines], gi) => (
        <Panel key={line} title={`Line ${line.replace('LINE-', '')}`} delay={0.05 * gi}>
          <div className="grid" style={{ gridTemplateColumns: 'repeat(auto-fill, minmax(250px, 1fr))', gap: 12 }}>
            {(machines ?? []).map((m, i) => (
              <MachineTile
                key={m.machine_id}
                health={m}
                tick={ticks[m.machine_id]}
                selected={selected === m.machine_id}
                onSelect={(id) => setSelected((c) => (c === id ? null : id))}
                delay={0.02 * i}
              />
            ))}
          </div>
        </Panel>
      ))}

      <AnimatePresence>
        {focus && (
          <motion.div
            initial={{ opacity: 0, y: 18 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: 18 }}
            transition={{ duration: 0.34, ease: [0.16, 1, 0.3, 1] }}
          >
            <Panel
              title={`${focus.machine_id} · last 48 hours`}
              meta={
                <div className="row" style={{ gap: 6 }}>
                  {STATUSES.map((s) => (
                    <button
                      key={s}
                      className="btn"
                      aria-pressed={focus.status === s}
                      onClick={async () => {
                        await setMachineStatus(focus.machine_id, s)
                        fleet.refetch()
                      }}
                    >
                      {s}
                    </button>
                  ))}
                  <button
                    className="btn"
                    style={{ color: 'var(--hazard-bright)', borderColor: 'var(--hazard)' }}
                    onClick={async () => {
                      if (!window.confirm(
                        `Retire ${focus.machine_id}? Its inspection history is removed too.`,
                      )) return
                      await deleteMachine(focus.machine_id)
                      setSelected(null)
                      fleet.refetch()
                    }}
                  >
                    Retire
                  </button>
                </div>
              }
            >
              <div className="row" style={{ gap: 26, flexWrap: 'wrap', marginBottom: 16 }}>
                <Dro label="Health" value={focus.health_score} decimals={0} tone="enamel" />
                <Dro label="Tool wear" value={focus.tool_wear_pct} unit="%" decimals={0} />
                <Dro label="PM due in" value={focus.maintenance_due_in_hours} unit="h" decimals={0} />
                <Dro label="Flagged 24h" value={focus.defects_24h} tone="hazard" />
                <Dro label="Inspected 24h" value={focus.inspected_24h} />
              </div>
              <p style={{ fontSize: 'var(--step--1)', color: 'var(--chalk-dim)', marginBottom: 14 }}>
                {focus.recommendation}
              </p>
              {trend.loading ? (
                <Loading label="Loading trend" />
              ) : (
                <ReactECharts option={trendOption} style={{ height: 230 }} notMerge />
              )}
            </Panel>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  )
}
