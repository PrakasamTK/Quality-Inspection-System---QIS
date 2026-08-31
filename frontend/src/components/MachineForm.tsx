import { AnimatePresence, motion } from 'framer-motion'
import { useState } from 'react'
import { createMachine, getKnownMachineTypes } from '../api/endpoints'
import { useApi } from '../hooks/useApi'
import type { MachineCreate } from '../types/api'

const BLANK: MachineCreate = {
  machine_id: '',
  machine_type: '',
  line: 'UNASSIGNED',
  nominal_spindle_rpm: 0,
  nominal_temp_c: 0,
  machine_age_days: 0,
  hours_since_maintenance: 0,
  tool_wear_min: 0,
  status: 'RUNNING',
}

const FIELDS: {
  key: keyof MachineCreate
  label: string
  hint: string
  numeric?: boolean
}[] = [
  { key: 'machine_id', label: 'Asset tag', hint: 'However you already label it — CNC-07, Press 3' },
  { key: 'machine_type', label: 'Type', hint: 'CNC_MILL, INJECTION_MOLDER, PRESS…' },
  { key: 'line', label: 'Line or cell', hint: 'Grouping only, not used by the model' },
  {
    key: 'nominal_spindle_rpm',
    label: 'Setpoint speed (rpm)',
    hint: 'Deviation from this is a feature. Use 0 if the machine has no spindle.',
    numeric: true,
  },
  {
    key: 'nominal_temp_c',
    label: 'Setpoint temperature (°C)',
    hint: 'Thermal deviation from setpoint is one of the strongest signals',
    numeric: true,
  },
  { key: 'machine_age_days', label: 'Age (days)', hint: 'Since commissioning', numeric: true },
]

interface Props {
  onCreated: () => void
}

/**
 * Registering a machine is an operator action, not a code change.
 *
 * The form asks only for what the model genuinely needs: what kind of machine
 * it is and what its setpoints are. Everything else is measured per part.
 */
export function MachineForm({ onCreated }: Props) {
  const [open, setOpen] = useState(false)
  const [form, setForm] = useState<MachineCreate>(BLANK)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [done, setDone] = useState<string | null>(null)

  const types = useApi(() => getKnownMachineTypes(), [])
  const known = types.data?.trained_on ?? []
  const isNewType =
    form.machine_type.length > 0 && !known.includes(form.machine_type.toUpperCase())

  const set = (k: keyof MachineCreate, v: string, numeric?: boolean) =>
    setForm((f) => ({ ...f, [k]: numeric ? Number(v) || 0 : v }))

  const submit = async () => {
    setBusy(true)
    setError(null)
    try {
      await createMachine({
        ...form,
        machine_id: form.machine_id.trim(),
        machine_type: form.machine_type.trim().toUpperCase().replace(/\s+/g, '_'),
        line: form.line.trim() || 'UNASSIGNED',
      })
      setDone(form.machine_id.trim())
      setForm(BLANK)
      onCreated()
      window.setTimeout(() => setDone(null), 4000)
      setOpen(false)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not register the machine')
    } finally {
      setBusy(false)
    }
  }

  const ready = form.machine_id.trim().length > 0 && form.machine_type.trim().length > 0

  return (
    <div className="col" style={{ gap: 12 }}>
      <div className="row" style={{ gap: 10 }}>
        <button className="btn btn--primary" onClick={() => setOpen((o) => !o)}>
          {open ? 'Cancel' : 'Register a machine'}
        </button>
        <AnimatePresence>
          {done && (
            <motion.span
              initial={{ opacity: 0, x: -8 }}
              animate={{ opacity: 1, x: 0 }}
              exit={{ opacity: 0 }}
              className="badge badge--pass stamp"
            >
              {done} added
            </motion.span>
          )}
        </AnimatePresence>
      </div>

      <AnimatePresence>
        {open && (
          <motion.div
            initial={{ opacity: 0, height: 0 }}
            animate={{ opacity: 1, height: 'auto' }}
            exit={{ opacity: 0, height: 0 }}
            transition={{ duration: 0.3, ease: [0.16, 1, 0.3, 1] }}
            style={{ overflow: 'hidden' }}
          >
            <div
              className="col"
              style={{
                gap: 14,
                padding: 16,
                marginTop: 4,
                background: 'var(--oxide-900)',
                border: '1px solid var(--edge)',
                boxShadow: 'var(--inset)',
              }}
            >
              <div
                className="grid"
                style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: 14 }}
              >
                {FIELDS.map((f, i) => (
                  <motion.label
                    key={f.key}
                    initial={{ opacity: 0, y: 8 }}
                    animate={{ opacity: 1, y: 0 }}
                    transition={{ delay: i * 0.035, duration: 0.28 }}
                    className="col"
                    style={{ gap: 5 }}
                  >
                    <span className="eyebrow" style={{ fontSize: 9 }}>
                      {f.label}
                    </span>
                    <input
                      className="field"
                      type={f.numeric ? 'number' : 'text'}
                      value={String(form[f.key] ?? '')}
                      onChange={(e) => set(f.key, e.target.value, f.numeric)}
                    />
                    <span className="muted" style={{ fontSize: 'var(--step--2)' }}>
                      {f.hint}
                    </span>
                  </motion.label>
                ))}
              </div>

              <AnimatePresence>
                {isNewType && (
                  <motion.p
                    initial={{ opacity: 0, y: -4 }}
                    animate={{ opacity: 1, y: 0 }}
                    exit={{ opacity: 0 }}
                    style={{
                      fontSize: 'var(--step--2)',
                      color: 'var(--chalk-dim)',
                      borderLeft: '2px solid var(--amber)',
                      paddingLeft: 10,
                      lineHeight: 1.5,
                    }}
                  >
                    <strong style={{ color: 'var(--amber)' }}>New machine type.</strong> The model
                    was trained on {known.join(', ') || 'no types yet'}. It will still score this
                    machine — the type is treated as unknown and the numeric process features carry
                    the decision. Accuracy improves once this type appears in a retrain.
                  </motion.p>
                )}
              </AnimatePresence>

              {error && (
                <motion.p
                  className="shake"
                  initial={{ opacity: 0 }}
                  animate={{ opacity: 1 }}
                  style={{ fontSize: 'var(--step--1)', color: 'var(--hazard-bright)' }}
                >
                  {error}
                </motion.p>
              )}

              <div className="row" style={{ gap: 10 }}>
                <button
                  className="btn btn--primary"
                  onClick={submit}
                  disabled={!ready || busy}
                  style={{ opacity: ready && !busy ? 1 : 0.45 }}
                >
                  {busy ? 'Registering…' : 'Add to the fleet'}
                </button>
                <span className="muted" style={{ fontSize: 'var(--step--2)' }}>
                  Scoreable on its next part. No retraining needed.
                </span>
              </div>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  )
}
