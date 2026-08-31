import { AnimatePresence, motion } from 'framer-motion'
import { useEffect, useState } from 'react'
import {
  explainInspection,
  getInspection,
  getInspections,
  postGroundTruth,
} from '../api/endpoints'
import { RiskBadge } from '../components/Badge'
import { Panel } from '../components/Panel'
import { ShapBars } from '../components/ShapBars'
import { Empty, ErrorState, Loading } from '../components/States'
import { useApi } from '../hooks/useApi'
import type { InspectionDetail } from '../types/api'

const PAGE = 40

const PROCESS_ROWS: [keyof InspectionDetail, string, string][] = [
  ['tool_wear_min', 'Tool wear', 'min'],
  ['vibration_rms_mm_s', 'Vibration', 'mm/s'],
  ['spindle_temp_c', 'Spindle temp', '°C'],
  ['coolant_flow_lpm', 'Coolant flow', 'L/min'],
  ['coolant_temp_c', 'Coolant temp', '°C'],
  ['cutting_force_n', 'Cutting force', 'N'],
  ['spindle_speed_rpm', 'Spindle speed', 'rpm'],
  ['feed_rate_mm_min', 'Feed rate', 'mm/min'],
  ['material_hardness_hb', 'Material hardness', 'HB'],
  ['hydraulic_pressure_bar', 'Hydraulic pressure', 'bar'],
  ['power_consumption_kw', 'Power draw', 'kW'],
  ['cycle_time_s', 'Cycle time', 's'],
  ['ambient_temp_c', 'Ambient temp', '°C'],
  ['ambient_humidity_pct', 'Ambient humidity', '%'],
  ['hours_since_maintenance', 'Since maintenance', 'h'],
  ['torque_nm', 'Torque', 'Nm'],
]

export function Inspections() {
  const [filters, setFilters] = useState({ machine_id: '', risk_band: '', result: '', shift: '' })
  const [offset, setOffset] = useState(0)
  const [selected, setSelected] = useState<string | null>(null)

  const list = useApi(
    () => getInspections({ ...filters, limit: PAGE, offset }),
    [filters, offset],
  )

  const detail = useApi<InspectionDetail | null>(
    () => (selected ? getInspection(selected) : Promise.resolve(null)),
    [selected],
  )
  const explanation = useApi<any>(
    () => (selected ? explainInspection(selected) : Promise.resolve(null)),
    [selected],
  )

  useEffect(() => setOffset(0), [filters])

  const set = (k: string, v: string) => setFilters((f) => ({ ...f, [k]: v }))

  return (
    <div className="col" style={{ gap: 'var(--sp-5)' }}>
      <Panel title="Filter parts">
        <div className="row" style={{ flexWrap: 'wrap', gap: 10 }}>
          <input
            className="field"
            placeholder="Machine (M-01)"
            value={filters.machine_id}
            onChange={(e) => set('machine_id', e.target.value.toUpperCase())}
            style={{ width: 150 }}
          />
          <select className="field" value={filters.risk_band} onChange={(e) => set('risk_band', e.target.value)}>
            <option value="">Any risk band</option>
            <option value="LOW">Low</option>
            <option value="ELEVATED">Elevated</option>
            <option value="HIGH">High</option>
            <option value="CRITICAL">Critical</option>
          </select>
          <select className="field" value={filters.result} onChange={(e) => set('result', e.target.value)}>
            <option value="">Any verdict</option>
            <option value="PASS">Passed</option>
            <option value="FAIL">Flagged</option>
          </select>
          <select className="field" value={filters.shift} onChange={(e) => set('shift', e.target.value)}>
            <option value="">Any shift</option>
            <option value="A">Shift A</option>
            <option value="B">Shift B</option>
            <option value="C">Shift C</option>
          </select>
          <button
            className="btn btn--ghost"
            onClick={() => setFilters({ machine_id: '', risk_band: '', result: '', shift: '' })}
          >
            Clear
          </button>
          <span className="spacer" />
          <span className="eyebrow">{list.data?.total ?? 0} parts match</span>
        </div>
      </Panel>

      <div className="grid" style={{ gridTemplateColumns: selected ? '1fr 400px' : '1fr', alignItems: 'start' }}>
        <Panel title="Inspection history" bodyStyle={{ padding: 0 }}>
          {list.loading && !list.data ? (
            <Loading label="Pulling records" />
          ) : list.error ? (
            <ErrorState message={list.error} onRetry={list.refetch} />
          ) : !list.data?.items.length ? (
            <Empty title="Nothing matches those filters" hint="Widen the window or clear a filter." />
          ) : (
            <>
              <div style={{ maxHeight: 620, overflow: 'auto' }}>
                <table className="table">
                  <thead>
                    <tr>
                      <th>Record</th>
                      <th>Machine</th>
                      <th>Product</th>
                      <th>Shift</th>
                      <th>Risk</th>
                      <th>Band</th>
                      <th>Verdict</th>
                      <th>Actual</th>
                    </tr>
                  </thead>
                  <tbody>
                    {list.data.items.map((r) => {
                      const flagged = r.predicted_defect === 1
                      const correct =
                        r.actual_defect === null ? null : r.actual_defect === r.predicted_defect
                      return (
                        <motion.tr
                          key={r.record_id}
                          data-selected={selected === r.record_id}
                          onClick={() => setSelected(r.record_id)}
                          initial={{ opacity: 0 }}
                          animate={{ opacity: 1 }}
                        >
                          <td className="data muted">{r.record_id}</td>
                          <td className="data">{r.machine_id}</td>
                          <td className="data muted">{r.product_code}</td>
                          <td className="muted">{r.shift}</td>
                          <td className="data" style={{ color: flagged ? 'var(--hazard-bright)' : 'var(--chalk)' }}>
                            {(r.defect_probability * 100).toFixed(1)}%
                          </td>
                          <td>
                            <RiskBadge band={r.risk_band} />
                          </td>
                          <td>
                            <span className={`badge badge--${flagged ? 'fail' : 'pass'}`}>
                              {flagged ? 'FAIL' : 'PASS'}
                            </span>
                          </td>
                          <td>
                            {r.actual_defect === null ? (
                              <span className="muted">pending</span>
                            ) : (
                              <span
                                className="data"
                                style={{ color: correct ? 'var(--enamel-bright)' : 'var(--hazard-bright)' }}
                              >
                                {r.actual_defect ? 'defect' : 'good'} {correct ? '✓' : '✗'}
                              </span>
                            )}
                          </td>
                        </motion.tr>
                      )
                    })}
                  </tbody>
                </table>
              </div>

              <div
                className="row row--between"
                style={{ padding: 'var(--sp-3) var(--sp-4)', borderTop: '1px solid var(--edge-hairline)' }}
              >
                <span className="eyebrow">
                  {offset + 1}–{offset + list.data.items.length} of {list.data.total}
                </span>
                <div className="row" style={{ gap: 8 }}>
                  <button
                    className="btn"
                    disabled={offset === 0}
                    style={{ opacity: offset === 0 ? 0.4 : 1 }}
                    onClick={() => setOffset(Math.max(offset - PAGE, 0))}
                  >
                    Previous
                  </button>
                  <button
                    className="btn"
                    disabled={!list.data.has_more}
                    style={{ opacity: list.data.has_more ? 1 : 0.4 }}
                    onClick={() => setOffset(offset + PAGE)}
                  >
                    Next
                  </button>
                </div>
              </div>
            </>
          )}
        </Panel>

        <AnimatePresence>
          {selected && (
            <motion.div
              initial={{ opacity: 0, x: 34 }}
              animate={{ opacity: 1, x: 0 }}
              exit={{ opacity: 0, x: 34 }}
              transition={{ duration: 0.32, ease: [0.16, 1, 0.3, 1] }}
            >
              <Panel
                title="Part detail"
                meta={
                  <button className="btn btn--ghost" onClick={() => setSelected(null)}>
                    Close
                  </button>
                }
              >
                {detail.loading ? (
                  <Loading label="Opening the traveller" />
                ) : detail.data ? (
                  <div className="col" style={{ gap: 16 }}>
                    <div className="col" style={{ gap: 4 }}>
                      <span className="data" style={{ fontSize: 'var(--step-1)' }}>
                        {detail.data.record_id}
                      </span>
                      <span className="muted" style={{ fontSize: 'var(--step--2)' }}>
                        {new Date(detail.data.inspected_at).toLocaleString()} · batch{' '}
                        {detail.data.batch_id} · operator {detail.data.operator_id}
                      </span>
                    </div>

                    <div className="row" style={{ gap: 10, flexWrap: 'wrap' }}>
                      <RiskBadge band={detail.data.risk_band} />
                      <span className={`badge badge--${detail.data.predicted_defect ? 'fail' : 'pass'}`}>
                        {detail.data.predicted_defect ? 'FLAGGED' : 'PASSED'}
                      </span>
                      <span className="data" style={{ fontSize: 'var(--step-1)' }}>
                        {(detail.data.defect_probability * 100).toFixed(2)}%
                      </span>
                    </div>

                    {explanation.data && (
                      <>
                        <div className="hairline" />
                        <div className="col" style={{ gap: 10 }}>
                          <span className="eyebrow">Why</span>
                          <p style={{ fontSize: 'var(--step--1)', color: 'var(--chalk-dim)', lineHeight: 1.5 }}>
                            {explanation.data.narrative}
                          </p>
                          <ShapBars factors={explanation.data.factors ?? []} />
                        </div>
                      </>
                    )}

                    <div className="hairline" />
                    <div className="col" style={{ gap: 5 }}>
                      <span className="eyebrow">Process snapshot</span>
                      {PROCESS_ROWS.filter(([key]) => detail.data![key] != null).map(
                        ([key, label, unit]) => (
                          <div
                            key={String(key)}
                            className="row row--between"
                            style={{ fontSize: 'var(--step--2)' }}
                          >
                            <span className="muted">{label}</span>
                            <span className="data">
                              {Number(detail.data![key]).toFixed(2)} {unit}
                            </span>
                          </div>
                        ),
                      )}
                      {PROCESS_ROWS.some(([key]) => detail.data![key] == null) && (
                        <span className="muted" style={{ fontSize: 'var(--step--2)', marginTop: 4 }}>
                          Sensors this line does not measure are omitted — a missing
                          reading is not a reading of zero.
                        </span>
                      )}
                    </div>

                    {detail.data.actual_defect === null && (
                      <>
                        <div className="hairline" />
                        <div className="col" style={{ gap: 8 }}>
                          <span className="eyebrow">Record the metrology result</span>
                          <div className="row" style={{ gap: 8 }}>
                            <button
                              className="btn"
                              onClick={async () => {
                                await postGroundTruth(detail.data!.record_id, 0)
                                detail.refetch()
                                list.refetch()
                              }}
                            >
                              Measured good
                            </button>
                            <button
                              className="btn btn--primary"
                              onClick={async () => {
                                await postGroundTruth(detail.data!.record_id, 1)
                                detail.refetch()
                                list.refetch()
                              }}
                            >
                              Measured defective
                            </button>
                          </div>
                        </div>
                      </>
                    )}
                  </div>
                ) : (
                  <Empty title="Select a part" />
                )}
              </Panel>
            </motion.div>
          )}
        </AnimatePresence>
      </div>
    </div>
  )
}
