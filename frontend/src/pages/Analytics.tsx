import ReactECharts from 'echarts-for-react'
import { motion } from 'framer-motion'
import { useMemo, useState } from 'react'
import {
  getByMachine,
  getByProduct,
  getByShift,
  getConfusionMatrix,
  getControlChart,
  getCostImpact,
  getPareto,
} from '../api/endpoints'
import { Dro } from '../components/Dro'
import { Panel } from '../components/Panel'
import { Empty, ErrorState, Loading } from '../components/States'
import { axis, baseOption, PALETTE, shortBucket } from '../components/chartTheme'
import { useApi } from '../hooks/useApi'

const WINDOWS = [24, 72, 168] as const

export function Analytics() {
  const [hours, setHours] = useState<number>(72)

  const machines = useApi(() => getByMachine(hours), [hours], 30000)
  const shifts = useApi(() => getByShift(hours), [hours], 30000)
  const products = useApi(() => getByProduct(hours), [hours], 30000)
  const pareto = useApi(() => getPareto(hours), [hours], 30000)
  const spc = useApi(() => getControlChart(hours), [hours], 30000)
  const cm = useApi(() => getConfusionMatrix(hours), [hours], 30000)
  const cost = useApi(() => getCostImpact(hours), [hours], 30000)

  const machineOption = useMemo(
    () =>
      baseOption({
        grid: { left: 58, right: 20, top: 14, bottom: 26 },
        xAxis: axis(undefined, {
          type: 'value',
          axisLabel: {
            color: PALETTE.graphite,
            fontFamily: "'IBM Plex Mono', monospace",
            fontSize: 10,
            formatter: (v: number) => `${(v * 100).toFixed(0)}%`,
          },
        }),
        yAxis: axis(undefined, {
          type: 'category',
          data: (machines.data ?? []).map((m) => m.key).reverse(),
          splitLine: { show: false },
        }),
        series: [
          {
            type: 'bar',
            data: (machines.data ?? [])
              .map((m) => ({
                value: m.defect_rate,
                itemStyle: {
                  color: m.defect_rate > 0.1 ? PALETTE.hazard : m.defect_rate > 0.06 ? PALETTE.amber : PALETTE.enamel,
                },
              }))
              .reverse(),
            barMaxWidth: 14,
          },
        ],
      }),
    [machines.data],
  )

  const paretoOption = useMemo(() => {
    const items = pareto.data ?? []
    return baseOption({
      grid: { left: 44, right: 46, top: 18, bottom: 44 },
      xAxis: axis(undefined, {
        type: 'category',
        data: items.map((i: any) => i.label.replace('_', ' ')),
        axisLabel: { color: PALETTE.graphite, fontSize: 9, rotate: 22 },
      }),
      yAxis: [
        axis(undefined, { type: 'value' }),
        axis(undefined, {
          type: 'value',
          max: 1,
          splitLine: { show: false },
          axisLabel: {
            color: PALETTE.graphite,
            fontFamily: "'IBM Plex Mono', monospace",
            fontSize: 10,
            formatter: (v: number) => `${(v * 100).toFixed(0)}%`,
          },
        }),
      ],
      series: [
        {
          name: 'Confirmed defects',
          type: 'bar',
          data: items.map((i: any) => i.count),
          itemStyle: { color: PALETTE.amber },
          barMaxWidth: 34,
        },
        {
          name: 'Cumulative',
          type: 'line',
          yAxisIndex: 1,
          data: items.map((i: any) => i.cumulative_share),
          lineStyle: { width: 2, color: PALETTE.hazard },
          itemStyle: { color: PALETTE.hazard },
          symbolSize: 6,
        },
      ],
    })
  }, [pareto.data])

  const spcOption = useMemo(() => {
    const pts = spc.data ?? []
    return baseOption({
      grid: { left: 48, right: 18, top: 18, bottom: 30 },
      xAxis: axis(undefined, {
        type: 'category',
        data: pts.map((p) => shortBucket(p.bucket)),
        boundaryGap: false,
      }),
      yAxis: axis(undefined, {
        type: 'value',
        axisLabel: {
          color: PALETTE.graphite,
          fontFamily: "'IBM Plex Mono', monospace",
          fontSize: 10,
          formatter: (v: number) => `${(v * 100).toFixed(1)}%`,
        },
      }),
      series: [
        {
          name: 'Upper control limit',
          type: 'line',
          data: pts.map((p) => p.ucl),
          symbol: 'none',
          lineStyle: { width: 1, color: PALETTE.hazard, type: 'dashed' },
        },
        {
          name: 'Centre line',
          type: 'line',
          data: pts.map((p) => p.center),
          symbol: 'none',
          lineStyle: { width: 1, color: PALETTE.graphite, type: 'dotted' },
        },
        {
          name: 'Lower control limit',
          type: 'line',
          data: pts.map((p) => p.lcl),
          symbol: 'none',
          lineStyle: { width: 1, color: PALETTE.hazard, type: 'dashed' },
        },
        {
          name: 'Defect rate',
          type: 'line',
          data: pts.map((p) => ({
            value: p.value,
            itemStyle: { color: p.out_of_control ? PALETTE.hazard : PALETTE.amber },
            symbolSize: p.out_of_control ? 10 : 5,
          })),
          lineStyle: { width: 2, color: PALETTE.amber },
          symbol: 'circle',
        },
      ],
    })
  }, [spc.data])

  const shiftOption = useMemo(
    () =>
      baseOption({
        grid: { left: 40, right: 16, top: 16, bottom: 26 },
        xAxis: axis(undefined, { type: 'category', data: (shifts.data ?? []).map((s) => `Shift ${s.key}`) }),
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
            type: 'bar',
            data: (shifts.data ?? []).map((s) => s.defect_rate),
            itemStyle: { color: PALETTE.brass },
            barMaxWidth: 44,
          },
        ],
      }),
    [shifts.data],
  )

  const productOption = useMemo(
    () =>
      baseOption({
        grid: { left: 40, right: 16, top: 16, bottom: 40 },
        xAxis: axis(undefined, {
          type: 'category',
          data: (products.data ?? []).map((p) => p.key.replace('PRD-', '')),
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
            type: 'bar',
            data: (products.data ?? []).map((p) => p.defect_rate),
            itemStyle: { color: PALETTE.enamel },
            barMaxWidth: 34,
          },
        ],
      }),
    [products.data],
  )

  if (machines.error) return <ErrorState message={machines.error} onRetry={machines.refetch} />

  const matrix = cm.data
  const cells = matrix
    ? [
        { label: 'True negative', value: matrix.tn, tone: 'var(--enamel)', hint: 'Good part, passed' },
        { label: 'False alarm', value: matrix.fp, tone: 'var(--band-elevated)', hint: 'Good part, re-inspected' },
        { label: 'Missed defect', value: matrix.fn, tone: 'var(--hazard)', hint: 'Defect shipped' },
        { label: 'Caught defect', value: matrix.tp, tone: 'var(--amber)', hint: 'Defect stopped' },
      ]
    : []

  return (
    <div className="col" style={{ gap: 'var(--sp-5)' }}>
      <Panel>
        <div className="row row--between" style={{ flexWrap: 'wrap', gap: 16 }}>
          <div className="col" style={{ gap: 2 }}>
            <span className="title" style={{ fontSize: 'var(--step-3)' }}>
              Quality
            </span>
            <span className="eyebrow">Where the defects are coming from</span>
          </div>
          <div className="row" style={{ gap: 6 }}>
            {WINDOWS.map((w) => (
              <button key={w} className="btn" aria-pressed={hours === w} onClick={() => setHours(w)}>
                {w >= 168 ? '7d' : `${w}h`}
              </button>
            ))}
          </div>
        </div>
      </Panel>

      {/* --- live model accuracy ------------------------------------------ */}
      <div className="grid" style={{ gridTemplateColumns: '1fr 1fr' }}>
        <Panel title="Live accuracy on measured parts" delay={0.04}>
          {cm.loading && !matrix ? (
            <Loading label="Counting outcomes" />
          ) : !matrix || matrix.evaluated === 0 ? (
            <Empty
              title="No metrology results yet"
              hint="Record a measured result on the Parts page to start scoring the model."
            />
          ) : (
            <div className="col" style={{ gap: 14 }}>
              <div className="grid" style={{ gridTemplateColumns: '1fr 1fr', gap: 8 }}>
                {cells.map((c, i) => (
                  <motion.div
                    key={c.label}
                    initial={{ opacity: 0, scale: 0.94 }}
                    animate={{ opacity: 1, scale: 1 }}
                    transition={{ duration: 0.36, delay: i * 0.06, ease: [0.16, 1, 0.3, 1] }}
                    style={{
                      padding: '12px 14px',
                      background: 'var(--oxide-900)',
                      borderLeft: `3px solid ${c.tone}`,
                      boxShadow: 'var(--inset)',
                    }}
                  >
                    <span className="eyebrow" style={{ fontSize: 9 }}>
                      {c.label}
                    </span>
                    <div className="data" style={{ fontSize: 'var(--step-3)', color: c.tone, lineHeight: 1.15 }}>
                      {c.value.toLocaleString()}
                    </div>
                    <span className="muted" style={{ fontSize: 'var(--step--2)' }}>
                      {c.hint}
                    </span>
                  </motion.div>
                ))}
              </div>
              <div className="row" style={{ gap: 24, flexWrap: 'wrap' }}>
                <Dro label="Precision" value={matrix.precision * 100} unit="%" decimals={1} />
                <Dro label="Recall" value={matrix.recall * 100} unit="%" decimals={1} tone="enamel" />
                <Dro label="F1" value={matrix.f1 * 100} unit="%" decimals={1} />
                <Dro label="Measured" value={matrix.evaluated} tone="chalk" />
              </div>
            </div>
          )}
        </Panel>

        <Panel title="What the model is worth" delay={0.08}>
          {cost.loading && !cost.data ? (
            <Loading label="Costing the window" />
          ) : cost.data ? (
            <div className="col" style={{ gap: 16 }}>
              <p style={{ fontSize: 'var(--step--1)', color: 'var(--chalk-dim)', lineHeight: 1.55 }}>
                Priced at {cost.data.cost_false_negative}:1 — a defect that reaches the customer costs
                ten times a re-inspection. Compared with shipping without screening, the model avoids{' '}
                <strong style={{ color: 'var(--amber)' }}>
                  {cost.data.savings_pct.toFixed(1)}%
                </strong>{' '}
                of that cost over the window.
              </p>
              <div className="row" style={{ gap: 24, flexWrap: 'wrap' }}>
                <Dro label="Defects caught" value={matrix?.tp ?? 0} tone="enamel" />
                <Dro label="Missed" value={cost.data.missed_defects} tone="hazard" />
                <Dro label="Re-inspections" value={cost.data.false_alarms} />
                <Dro label="Cost avoided" value={cost.data.savings_vs_inspect_none} decimals={0} wide />
              </div>
              <div className="col" style={{ gap: 6 }}>
                {[
                  { label: 'No screening', v: cost.data.baseline_cost_inspect_none, c: 'var(--hazard)' },
                  { label: 'Inspect everything', v: cost.data.baseline_cost_inspect_all, c: 'var(--band-elevated)' },
                  { label: 'With QIS', v: cost.data.model_cost, c: 'var(--enamel)' },
                ].map((row, i) => {
                  const max = Math.max(
                    cost.data!.baseline_cost_inspect_none,
                    cost.data!.baseline_cost_inspect_all,
                    cost.data!.model_cost,
                    1,
                  )
                  return (
                    <div key={row.label} className="col" style={{ gap: 3 }}>
                      <div className="row row--between" style={{ fontSize: 'var(--step--2)' }}>
                        <span className="muted">{row.label}</span>
                        <span className="data">{row.v.toLocaleString()}</span>
                      </div>
                      <div style={{ height: 7, background: 'var(--oxide-900)', boxShadow: 'var(--inset)' }}>
                        <motion.div
                          initial={{ width: 0 }}
                          animate={{ width: `${(row.v / max) * 100}%` }}
                          transition={{ duration: 0.7, delay: 0.1 + i * 0.09, ease: [0.16, 1, 0.3, 1] }}
                          style={{ height: '100%', background: row.c }}
                        />
                      </div>
                    </div>
                  )
                })}
              </div>
            </div>
          ) : null}
        </Panel>
      </div>

      {/* --- SPC ---------------------------------------------------------- */}
      <Panel
        title="Process control chart"
        delay={0.12}
        meta={<span className="eyebrow">red points breach 3σ limits</span>}
      >
        {spc.loading && !spc.data ? <Loading /> : <ReactECharts option={spcOption} style={{ height: 260 }} notMerge />}
      </Panel>

      {/* --- breakdowns ---------------------------------------------------- */}
      <div className="grid" style={{ gridTemplateColumns: '1fr 1fr' }}>
        <Panel title="Defect rate by machine" delay={0.16}>
          <ReactECharts option={machineOption} style={{ height: 320 }} notMerge />
        </Panel>
        <Panel title="Defect types (Pareto)" delay={0.2}>
          {(pareto.data ?? []).length === 0 ? (
            <Empty title="No confirmed defect types yet" hint="Confirmed types appear once metrology is recorded." />
          ) : (
            <ReactECharts option={paretoOption} style={{ height: 320 }} notMerge />
          )}
        </Panel>
      </div>

      <div className="grid" style={{ gridTemplateColumns: '1fr 1fr' }}>
        <Panel title="By shift" delay={0.24}>
          <ReactECharts option={shiftOption} style={{ height: 220 }} notMerge />
        </Panel>
        <Panel title="By product" delay={0.28}>
          <ReactECharts option={productOption} style={{ height: 220 }} notMerge />
        </Panel>
      </div>
    </div>
  )
}
