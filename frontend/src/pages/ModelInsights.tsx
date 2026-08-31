import {
  CategoryScale,
  Chart as ChartJS,
  Filler,
  Legend,
  LineElement,
  LinearScale,
  PointElement,
  Title,
  Tooltip,
} from 'chart.js'
import { motion } from 'framer-motion'
import { useEffect, useMemo, useState } from 'react'
import { Line } from 'react-chartjs-2'
import {
  getCurves,
  getFeatureImportance,
  getHeadline,
  getModelInfo,
  getRobustness,
  getThresholdSweep,
  simulateThreshold,
} from '../api/endpoints'
import { Dro } from '../components/Dro'
import { Panel } from '../components/Panel'
import { ErrorState, Loading } from '../components/States'
import { PALETTE } from '../components/chartTheme'
import { useApi } from '../hooks/useApi'
import type { ThresholdSim } from '../types/api'

ChartJS.register(CategoryScale, LinearScale, PointElement, LineElement, Title, Tooltip, Legend, Filler)

/* Chart.js is used on this page (rather than ECharts) because the ROC / PR /
   calibration curves are plain XY line plots with a fixed 1:1 aspect — the
   lighter library is the right tool, and it keeps the heavy ECharts bundle off
   a page that is not the operator's default view. */

const chartOptions = (xLabel: string, yLabel: string) => ({
  responsive: true,
  maintainAspectRatio: false,
  interaction: { mode: 'nearest' as const, intersect: false },
  plugins: {
    legend: {
      labels: { color: PALETTE.graphite, font: { family: "'IBM Plex Sans', sans-serif", size: 11 }, boxWidth: 10 },
    },
    tooltip: {
      backgroundColor: '#1f1a15',
      borderColor: PALETTE.edge,
      borderWidth: 1,
      titleColor: PALETTE.chalk,
      bodyColor: PALETTE.chalk,
      bodyFont: { family: "'IBM Plex Mono', monospace", size: 11 },
    },
  },
  scales: {
    x: {
      type: 'linear' as const,
      min: 0,
      max: 1,
      title: { display: true, text: xLabel, color: PALETTE.graphite, font: { size: 10 } },
      grid: { color: 'rgba(237,228,216,0.05)' },
      ticks: { color: PALETTE.graphite, font: { family: "'IBM Plex Mono', monospace", size: 10 } },
    },
    y: {
      min: 0,
      max: 1,
      title: { display: true, text: yLabel, color: PALETTE.graphite, font: { size: 10 } },
      grid: { color: 'rgba(237,228,216,0.05)' },
      ticks: { color: PALETTE.graphite, font: { family: "'IBM Plex Mono', monospace", size: 10 } },
    },
  },
  animation: { duration: 900, easing: 'easeOutCubic' as const },
})

export function ModelInsights() {
  const info = useApi(() => getModelInfo(), [])
  const headline = useApi(() => getHeadline(), [])
  const curves = useApi(() => getCurves(), [])
  const importance = useApi(() => getFeatureImportance(16), [])
  const robustness = useApi(() => getRobustness(), [])
  const sweep = useApi(() => getThresholdSweep(), [])

  const [candidate, setCandidate] = useState(0.5)
  const [sim, setSim] = useState<ThresholdSim | null>(null)

  useEffect(() => {
    if (headline.data) setCandidate(headline.data.threshold)
  }, [headline.data])

  useEffect(() => {
    let cancelled = false
    const t = window.setTimeout(async () => {
      try {
        const r = await simulateThreshold(candidate)
        if (!cancelled) setSim(r)
      } catch {
        /* the slider is exploratory; a failed what-if is not worth an error state */
      }
    }, 130)
    return () => {
      cancelled = true
      window.clearTimeout(t)
    }
  }, [candidate])

  const rocData = useMemo(
    () => ({
      datasets: [
        {
          label: 'ROC',
          data: (curves.data?.roc ?? []).map((p) => ({ x: p.x, y: p.y })),
          borderColor: PALETTE.amber,
          backgroundColor: 'rgba(242,161,27,0.16)',
          borderWidth: 2,
          pointRadius: 0,
          fill: true,
          tension: 0.2,
        },
        {
          label: 'Random guess',
          data: [
            { x: 0, y: 0 },
            { x: 1, y: 1 },
          ],
          borderColor: PALETTE.graphite,
          borderDash: [5, 5],
          borderWidth: 1,
          pointRadius: 0,
        },
      ],
    }),
    [curves.data],
  )

  const prData = useMemo(
    () => ({
      datasets: [
        {
          label: 'Precision–recall',
          data: (curves.data?.pr ?? []).map((p) => ({ x: p.x, y: p.y })),
          borderColor: PALETTE.enamelBright ?? PALETTE.enamel,
          backgroundColor: 'rgba(110,155,126,0.16)',
          borderWidth: 2,
          pointRadius: 0,
          fill: true,
          tension: 0.2,
        },
      ],
    }),
    [curves.data],
  )

  const calibData = useMemo(
    () => ({
      datasets: [
        {
          label: 'Observed vs predicted',
          data: (curves.data?.calibration ?? []).map((p) => ({ x: p.predicted, y: p.observed })),
          borderColor: PALETTE.brass,
          backgroundColor: PALETTE.brass,
          borderWidth: 2,
          pointRadius: 4,
          tension: 0.15,
        },
        {
          label: 'Perfect calibration',
          data: [
            { x: 0, y: 0 },
            { x: 1, y: 1 },
          ],
          borderColor: PALETTE.graphite,
          borderDash: [5, 5],
          borderWidth: 1,
          pointRadius: 0,
        },
      ],
    }),
    [curves.data],
  )

  if (info.loading && !info.data) return <Loading label="Opening the model card" />
  if (info.error) return <ErrorState message={info.error} onRetry={info.refetch} />

  const h = headline.data
  const maxGain = Math.max(...(importance.data ?? []).map((f) => f.normalized), 0.0001)
  const current = sweep.data?.find((s) => s.is_current)

  return (
    <div className="col" style={{ gap: 'var(--sp-5)' }}>
      {/* --- model card ---------------------------------------------------- */}
      <Panel live riveted>
        <div className="row row--between" style={{ flexWrap: 'wrap', gap: 22, alignItems: 'flex-end' }}>
          <div className="col" style={{ gap: 4 }}>
            <span className="eyebrow">
              Serving now · {info.data?.dataset_label || info.data?.dataset}
            </span>
            <span className="title" style={{ fontSize: 'var(--step-4)' }}>
              {info.data?.model_type}{' '}
              <span style={{ color: 'var(--amber)' }}>v{info.data?.model_version}</span>
            </span>
            <span className="muted" style={{ fontSize: 'var(--step--2)' }}>
              {info.data?.n_features} features · {info.data?.dataset_rows.toLocaleString()} training rows ·{' '}
              {((info.data?.dataset_defect_rate ?? 0) * 100).toFixed(2)}% defect rate ·{' '}
              {info.data?.split_strategy} split
            </span>
          </div>
          {h && (
            <div className="row" style={{ gap: 24, flexWrap: 'wrap' }}>
              <Dro label="ROC-AUC" value={h.roc_auc} decimals={4} wide />
              <Dro label="PR-AUC" value={h.pr_auc} decimals={4} />
              <Dro label="Precision" value={h.precision * 100} unit="%" decimals={1} />
              <Dro label="Recall" value={h.recall * 100} unit="%" decimals={1} tone="enamel" />
            </div>
          )}
        </div>
      </Panel>

      {/* --- honesty panel -------------------------------------------------- */}
      {robustness.data && (
        <Panel title="Does it hold up over time?" delay={0.04}>
          <div className="row" style={{ gap: 28, flexWrap: 'wrap', alignItems: 'flex-start' }}>
            <div className="row" style={{ gap: 24 }}>
              <Dro label="Random split" value={h?.roc_auc ?? 0} decimals={4} wide />
              <Dro
                label="Temporal split"
                value={robustness.data.test?.roc_auc ?? 0}
                decimals={4}
                tone="enamel"
                wide
              />
            </div>
            <p style={{ fontSize: 'var(--step--1)', color: 'var(--chalk-dim)', maxWidth: 560, lineHeight: 1.6 }}>
              The temporal split trains on older production and tests on the most recent slice. It scores
              lower because machine age and wear cycles drift forward, and that gap is the useful number:
              it is a direct measure of how fast the model goes stale, and therefore how often it needs
              retraining.
            </p>
          </div>
        </Panel>
      )}

      {/* --- curves --------------------------------------------------------- */}
      <div className="grid" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(320px, 1fr))' }}>
        <Panel title="ROC curve" delay={0.08}>
          {curves.loading ? <Loading /> : (
            <div style={{ height: 250 }}>
              <Line data={rocData} options={chartOptions('False positive rate', 'True positive rate')} />
            </div>
          )}
        </Panel>
        <Panel title="Precision–recall" delay={0.12}>
          {curves.loading ? <Loading /> : (
            <div style={{ height: 250 }}>
              <Line data={prData} options={chartOptions('Recall', 'Precision')} />
            </div>
          )}
        </Panel>
        <Panel title="Calibration" delay={0.16}>
          {curves.loading ? <Loading /> : (
            <div style={{ height: 250 }}>
              <Line data={calibData} options={chartOptions('Predicted probability', 'Observed rate')} />
            </div>
          )}
        </Panel>
      </div>

      {/* --- threshold what-if ---------------------------------------------- */}
      <Panel title="Move the action limit" delay={0.2} live>
        <div className="grid" style={{ gridTemplateColumns: '1fr 1fr', gap: 26 }}>
          <div className="col" style={{ gap: 14 }}>
            <p style={{ fontSize: 'var(--step--1)', color: 'var(--chalk-dim)', lineHeight: 1.6 }}>
              The model outputs a probability; the action limit turns it into a decision. Lower it and you
              catch more defects but re-inspect more good parts. The shipped limit of{' '}
              <strong style={{ color: 'var(--amber)' }}>{(current?.threshold ?? 0.5).toFixed(2)}</strong>{' '}
              is the point that minimises expected cost when a missed defect is priced at ten
              re-inspections — not the default 0.5.
            </p>

            <div className="col" style={{ gap: 8 }}>
              <div className="row row--between">
                <span className="eyebrow">Candidate limit</span>
                <span className="data" style={{ color: 'var(--amber)', fontSize: 'var(--step-1)' }}>
                  {candidate.toFixed(2)}
                </span>
              </div>
              <input
                type="range"
                min={0.02}
                max={0.95}
                step={0.01}
                value={candidate}
                onChange={(e) => setCandidate(Number(e.target.value))}
                style={{ width: '100%', accentColor: PALETTE.amber }}
                aria-label="Candidate action limit"
              />
              <div className="row row--between">
                <span className="muted" style={{ fontSize: 'var(--step--2)' }}>
                  catch more defects
                </span>
                <span className="muted" style={{ fontSize: 'var(--step--2)' }}>
                  fewer false alarms
                </span>
              </div>
            </div>
          </div>

          <div className="col" style={{ gap: 14 }}>
            {sim ? (
              <motion.div
                key={sim.threshold}
                initial={{ opacity: 0, y: 6 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.22 }}
                className="row"
                style={{ gap: 22, flexWrap: 'wrap' }}
              >
                <Dro label="Precision" value={sim.precision * 100} unit="%" decimals={1} />
                <Dro label="Recall" value={sim.recall * 100} unit="%" decimals={1} tone="enamel" />
                <Dro label="Missed defects" value={sim.missed_defects} tone="hazard" />
                <Dro label="Re-inspections" value={sim.false_alarms} />
                <Dro label="Expected cost" value={sim.expected_cost} decimals={0} wide />
              </motion.div>
            ) : (
              <Loading label="Simulating" />
            )}
            {sim?.is_current && (
              <span className="badge badge--high" style={{ alignSelf: 'flex-start' }}>
                This is the shipped limit
              </span>
            )}
          </div>
        </div>
      </Panel>

      {/* --- feature importance ---------------------------------------------- */}
      <Panel title="What the model actually looks at" delay={0.24}>
        {importance.loading ? (
          <Loading />
        ) : (
          <div className="col" style={{ gap: 9 }}>
            {(importance.data ?? []).map((f, i) => (
              <div key={f.feature} className="col" style={{ gap: 4 }}>
                <div className="row row--between" style={{ fontSize: 'var(--step--2)' }}>
                  <span style={{ color: 'var(--chalk-dim)' }}>{f.label}</span>
                  <span className="data muted">{(f.normalized * 100).toFixed(2)}%</span>
                </div>
                <div style={{ height: 7, background: 'var(--oxide-900)', boxShadow: 'var(--inset)' }}>
                  <motion.div
                    initial={{ width: 0 }}
                    animate={{ width: `${(f.normalized / maxGain) * 100}%` }}
                    transition={{ duration: 0.65, delay: i * 0.035, ease: [0.16, 1, 0.3, 1] }}
                    style={{
                      height: '100%',
                      background: i === 0 ? 'var(--amber)' : i < 4 ? 'var(--amber-dim)' : 'var(--edge-bright)',
                    }}
                  />
                </div>
              </div>
            ))}
          </div>
        )}
      </Panel>
    </div>
  )
}
