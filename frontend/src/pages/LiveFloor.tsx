import ReactECharts from 'echarts-for-react'
import { AnimatePresence, motion } from 'framer-motion'
import { useMemo, useState } from 'react'
import { getFleetHealth, getScoreboard } from '../api/endpoints'
import { Dro } from '../components/Dro'
import { MachineTile } from '../components/MachineTile'
import { Panel } from '../components/Panel'
import { RiskDial } from '../components/RiskDial'
import { ShapBars } from '../components/ShapBars'
import { Empty, ErrorState, Loading } from '../components/States'
import { TravelCard } from '../components/TravelCard'
import { axis, baseOption, PALETTE, shortBucket } from '../components/chartTheme'
import { useApi } from '../hooks/useApi'
import type { LiveInspection, MachineTick } from '../types/api'

interface Props {
  feed: LiveInspection[]
  ticks: Record<string, MachineTick>
  kpiPulse: number
}

const WINDOWS = [6, 24, 72] as const

export function LiveFloor({ feed, ticks, kpiPulse }: Props) {
  const [hours, setHours] = useState<number>(24)
  const board = useApi(() => getScoreboard(hours), [hours, kpiPulse], 20000)
  const fleet = useApi(() => getFleetHealth(hours), [hours, kpiPulse], 25000)

  const [focused, setFocused] = useState<string | null>(null)

  // The newest part drives the dial; before any live frame arrives, fall back
  // to the window's mean risk so the dial is never blank on first paint.
  const newest = feed[0]
  const dialValue = newest?.defect_probability ?? board.data?.kpis.mean_risk ?? 0
  const threshold = newest?.threshold_used ?? board.data?.kpis.mean_risk ?? 0.5

  const trendOption = useMemo(() => {
    const pts = board.data?.trend ?? []
    return baseOption({
      grid: { left: 44, right: 46, top: 20, bottom: 30 },
      xAxis: axis(undefined, {
        type: 'category',
        data: pts.map((p) => shortBucket(p.bucket)),
        boundaryGap: false,
      }),
      yAxis: [
        axis(undefined, {
          type: 'value',
          axisLabel: {
            color: PALETTE.graphite,
            fontFamily: "'IBM Plex Mono', monospace",
            fontSize: 10,
            formatter: (v: number) => `${(v * 100).toFixed(0)}%`,
          },
        }),
        axis(undefined, { type: 'value', splitLine: { show: false } }),
      ],
      series: [
        {
          name: 'Parts inspected',
          type: 'bar',
          yAxisIndex: 1,
          data: pts.map((p) => p.inspected),
          itemStyle: { color: 'rgba(154,142,128,0.22)' },
          barMaxWidth: 15,
        },
        {
          name: 'Flagged rate',
          type: 'line',
          smooth: 0.35,
          symbol: 'circle',
          symbolSize: 5,
          data: pts.map((p) => p.defect_rate),
          lineStyle: { width: 2, color: PALETTE.amber },
          itemStyle: { color: PALETTE.amber },
          areaStyle: {
            color: {
              type: 'linear',
              x: 0, y: 0, x2: 0, y2: 1,
              colorStops: [
                { offset: 0, color: 'rgba(242,161,27,0.26)' },
                { offset: 1, color: 'rgba(242,161,27,0)' },
              ],
            },
          },
        },
      ],
    })
  }, [board.data])

  const riskHistOption = useMemo(() => {
    const bins = board.data?.risk_distribution ?? []
    return baseOption({
      grid: { left: 40, right: 12, top: 16, bottom: 28 },
      tooltip: { trigger: 'axis' },
      xAxis: axis(undefined, {
        type: 'category',
        data: bins.map((b) => `${(b.lower * 100).toFixed(0)}`),
      }),
      yAxis: axis(undefined, { type: 'value' }),
      series: [
        {
          type: 'bar',
          data: bins.map((b) => ({
            value: b.count,
            itemStyle: {
              color:
                b.lower >= 0.85
                  ? PALETTE.hazard
                  : b.lower >= 0.6
                    ? PALETTE.amber
                    : b.lower >= 0.3
                      ? PALETTE.brass
                      : PALETTE.enamel,
            },
          })),
          barMaxWidth: 17,
        },
      ],
    })
  }, [board.data])

  if (board.loading && !board.data) return <Loading label="Reading the line" />
  if (board.error) return <ErrorState message={board.error} onRetry={board.refetch} />

  const k = board.data!.kpis
  const focusedHealth = fleet.data?.find((f) => f.machine_id === focused)

  return (
    <div className="col" style={{ gap: 'var(--sp-5)' }}>
      {/* ------------------------------------------------ DRO header */}
      <Panel live riveted delay={0}>
        <div className="row row--between" style={{ alignItems: 'flex-end', flexWrap: 'wrap', gap: 20 }}>
          <div className="row" style={{ gap: 22, flexWrap: 'wrap' }}>
            <Dro label="Parts inspected" value={k.inspected} wide />
            <Dro label="Flagged" value={k.defects_predicted} tone="hazard" />
            <Dro label="First-pass yield" value={k.first_pass_yield * 100} unit="%" decimals={1} tone="enamel" />
            <Dro label="Process sigma" value={k.sigma_level} decimals={2} />
            <Dro label="Throughput" value={k.throughput_per_hour} unit="/h" decimals={1} />
            <Dro label="Open alerts" value={k.open_alerts} tone={k.open_alerts > 0 ? 'hazard' : 'chalk'} />
          </div>

          <div className="row" style={{ gap: 6 }}>
            {WINDOWS.map((w) => (
              <button
                key={w}
                className="btn"
                aria-pressed={hours === w}
                onClick={() => setHours(w)}
              >
                {w}h
              </button>
            ))}
          </div>
        </div>
      </Panel>

      {/* ------------------------------------------------ dial + feed + trend */}
      <div className="grid" style={{ gridTemplateColumns: 'minmax(260px, 300px) 1fr minmax(300px, 340px)' }}>
        <Panel title="Latest part" delay={0.05} live>
          <RiskDial value={dialValue} threshold={threshold} />

          <div className="hairline" style={{ margin: '16px 0 14px' }} />

          <AnimatePresence mode="wait">
            {newest ? (
              <motion.div
                key={newest.record_id}
                initial={{ opacity: 0, y: 8 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -8 }}
                transition={{ duration: 0.28 }}
                className="col"
                style={{ gap: 10 }}
              >
                <div className="row row--between">
                  <span className="data" style={{ fontSize: 'var(--step--1)' }}>
                    {newest.machine_id} · {newest.product_code}
                  </span>
                  <span className={`badge badge--${newest.risk_band.toLowerCase()}`}>
                    {newest.risk_band}
                  </span>
                </div>
                <ShapBars factors={newest.top_factors?.slice(0, 4) ?? []} />
                <p style={{ fontSize: 'var(--step--2)', color: 'var(--chalk-dim)', lineHeight: 1.45 }}>
                  {newest.recommendation}
                </p>
              </motion.div>
            ) : (
              <Empty
                key="idle"
                title="Waiting for the next part"
                hint="The line pushes a new reading every couple of seconds."
              />
            )}
          </AnimatePresence>
        </Panel>

        <Panel
          title={`Flagged rate · last ${hours}h`}
          delay={0.1}
          meta={<span className="eyebrow">bars = volume</span>}
        >
          <ReactECharts option={trendOption} style={{ height: 236 }} notMerge />
          <div className="hairline" style={{ margin: '14px 0' }} />
          <span className="eyebrow" style={{ display: 'block', marginBottom: 8 }}>
            Risk distribution (%)
          </span>
          <ReactECharts option={riskHistOption} style={{ height: 132 }} notMerge />
        </Panel>

        <Panel
          title="Live feed"
          delay={0.15}
          live
          meta={<span className="eyebrow">{feed.length} buffered</span>}
          bodyStyle={{ maxHeight: 560, overflowY: 'auto', display: 'flex', flexDirection: 'column', gap: 8 }}
        >
          <AnimatePresence initial={false}>
            {feed.length === 0 ? (
              <Empty
                key="empty"
                title="No parts yet"
                hint="Start the simulator from the API, or post to /predict?persist=true."
              />
            ) : (
              feed.slice(0, 24).map((item, i) => (
                <TravelCard key={item.record_id} item={item} index={i} />
              ))
            )}
          </AnimatePresence>
        </Panel>
      </div>

      {/* ------------------------------------------------ machine floor */}
      <Panel
        title="Machine floor"
        delay={0.2}
        meta={
          <span className="eyebrow">
            {k.machines_running}/{k.machines_total} running
          </span>
        }
      >
        {fleet.loading && !fleet.data ? (
          <Loading label="Polling machines" />
        ) : (
          <div
            className="grid"
            style={{ gridTemplateColumns: 'repeat(auto-fill, minmax(252px, 1fr))', gap: 12 }}
          >
            {(fleet.data ?? []).map((m, i) => (
              <MachineTile
                key={m.machine_id}
                health={m}
                tick={ticks[m.machine_id]}
                selected={focused === m.machine_id}
                onSelect={(id) => setFocused((cur) => (cur === id ? null : id))}
                delay={0.02 * i}
              />
            ))}
          </div>
        )}

        <AnimatePresence>
          {focusedHealth && (
            <motion.div
              initial={{ opacity: 0, height: 0 }}
              animate={{ opacity: 1, height: 'auto' }}
              exit={{ opacity: 0, height: 0 }}
              transition={{ duration: 0.3, ease: [0.16, 1, 0.3, 1] }}
              style={{ overflow: 'hidden' }}
            >
              <div className="hairline" style={{ margin: '16px 0 14px' }} />
              <div className="row row--between" style={{ flexWrap: 'wrap', gap: 16 }}>
                <div className="col" style={{ gap: 4 }}>
                  <span className="title" style={{ fontSize: 'var(--step-2)' }}>
                    {focusedHealth.machine_id}
                  </span>
                  <p style={{ fontSize: 'var(--step--1)', color: 'var(--chalk-dim)', maxWidth: 520 }}>
                    {focusedHealth.recommendation}
                  </p>
                </div>
                <div className="row" style={{ gap: 20 }}>
                  <Dro label="Health" value={focusedHealth.health_score} decimals={0} tone="enamel" />
                  <Dro label="Tool wear" value={focusedHealth.tool_wear_pct} unit="%" decimals={0} />
                  <Dro
                    label="PM due in"
                    value={focusedHealth.maintenance_due_in_hours}
                    unit="h"
                    decimals={0}
                  />
                </div>
              </div>
            </motion.div>
          )}
        </AnimatePresence>
      </Panel>
    </div>
  )
}
