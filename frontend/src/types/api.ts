/** Contracts mirrored from the FastAPI Pydantic schemas. */

export type RiskBand = 'LOW' | 'ELEVATED' | 'HIGH' | 'CRITICAL'
export type Verdict = 'PASS' | 'FAIL'
export type MachineStatus = 'RUNNING' | 'IDLE' | 'MAINTENANCE' | 'FAULT'
export type Severity = 'INFO' | 'WARNING' | 'CRITICAL'

export interface Paginated<T> {
  items: T[]
  total: number
  limit: number
  offset: number
  has_more: boolean
}

export interface ContributingFactor {
  feature: string
  raw_feature?: string
  value: number
  contribution: number
  direction: 'INCREASES_RISK' | 'REDUCES_RISK'
}

export interface Prediction {
  record_id: string
  machine_id: string
  product_code: string
  defect_probability: number
  predicted_defect: boolean
  verdict: Verdict
  risk_band: RiskBand
  threshold_used: number
  confidence: number
  model_version: string
  inference_ms: number
  top_factors: ContributingFactor[]
  recommendation: string
}

export interface Inspection {
  record_id: string
  inspected_at: string
  machine_id: string
  batch_id: string
  product_code: string
  operator_id: string
  shift: string
  defect_probability: number
  predicted_defect: number
  risk_band: RiskBand
  threshold_used: number
  model_version: string
  inference_ms: number
  actual_defect: number | null
  defect_type: string | null
  defect_severity: string | null
  inspection_result: string | null
}

/** Every sensor is nullable: `null` means this plant does not measure it,
 *  which is not the same as a reading of zero. */
export interface InspectionDetail extends Inspection {
  spindle_speed_rpm: number | null
  feed_rate_mm_min: number | null
  cutting_force_n: number | null
  vibration_rms_mm_s: number | null
  tool_wear_min: number | null
  spindle_temp_c: number | null
  coolant_temp_c: number | null
  coolant_flow_lpm: number | null
  hydraulic_pressure_bar: number | null
  ambient_temp_c: number | null
  ambient_humidity_pct: number | null
  power_consumption_kw: number | null
  cycle_time_s: number | null
  material_hardness_hb: number | null
  hours_since_maintenance: number | null
  torque_nm: number | null
  is_correct: boolean | null
}

export interface Machine {
  machine_id: string
  machine_type: string
  line: string
  status: MachineStatus
  nominal_spindle_rpm: number
  nominal_temp_c: number
  machine_age_days: number
  hours_since_maintenance: number
  tool_wear_min: number
  consecutive_fails: number
  last_seen_at: string | null
}

export interface MachineCreate {
  machine_id: string
  machine_type: string
  line: string
  nominal_spindle_rpm: number
  nominal_temp_c: number
  machine_age_days: number
  hours_since_maintenance: number
  tool_wear_min: number
  status: MachineStatus
}

export interface MachineHealth {
  machine_id: string
  machine_type: string
  line: string
  status: MachineStatus
  health_score: number
  tool_wear_pct: number
  maintenance_due_in_hours: number
  inspected_24h: number
  defects_24h: number
  defect_rate_24h: number
  mean_risk_24h: number
  open_alerts: number
  recommendation: string
}

export interface Alert {
  alert_id: string
  raised_at: string
  machine_id: string
  kind: string
  severity: Severity
  message: string
  metric_name: string | null
  metric_value: number | null
  threshold: number | null
  related_record_id: string | null
  acknowledged: number
  acknowledged_at: string | null
  acknowledged_by: string | null
}

export interface Kpis {
  window_hours: number
  inspected: number
  defects_predicted: number
  defects_actual: number
  predicted_defect_rate: number
  actual_defect_rate: number
  first_pass_yield: number
  mean_risk: number
  p95_risk: number
  sigma_level: number
  open_alerts: number
  machines_running: number
  machines_total: number
  throughput_per_hour: number
  mean_inference_ms: number
}

export interface RateByKey {
  key: string
  inspected: number
  defects: number
  defect_rate: number
}

export interface TrendPoint {
  bucket: string
  inspected: number
  defects: number
  defect_rate: number
  mean_risk: number
}

export interface ParetoItem {
  label: string
  count: number
  share: number
  cumulative_share: number
}

export interface RiskBin {
  lower: number
  upper: number
  count: number
}

export interface ControlPoint {
  bucket: string
  value: number
  center: number
  ucl: number
  lcl: number
  out_of_control: boolean
}

export interface Scoreboard {
  kpis: Kpis
  by_machine: RateByKey[]
  by_shift: RateByKey[]
  by_product: RateByKey[]
  risk_distribution: RiskBin[]
  defect_pareto: ParetoItem[]
  trend: TrendPoint[]
}

export interface ConfusionMatrix {
  tn: number
  fp: number
  fn: number
  tp: number
  precision: number
  recall: number
  f1: number
  accuracy: number
  evaluated: number
}

export interface CostImpact {
  window_hours: number
  cost_false_negative: number
  cost_false_positive: number
  missed_defects: number
  false_alarms: number
  model_cost: number
  baseline_cost_inspect_none: number
  baseline_cost_inspect_all: number
  savings_vs_inspect_none: number
  savings_pct: number
}

export interface ModelInfo {
  model_version: string
  model_type: string
  trained_at: string
  xgboost_version: string
  n_features: number
  dataset_rows: number
  dataset_defect_rate: number
  decision_threshold: number
  split_strategy: string
  loaded: boolean
  loaded_at: string | null
  dataset: string
  dataset_label: string
}

export interface HeadlineMetrics {
  roc_auc: number
  pr_auc: number
  precision: number
  recall: number
  f1: number
  threshold: number
}

export interface CurvePoint {
  x: number
  y: number
}

export interface Curves {
  roc: CurvePoint[]
  pr: CurvePoint[]
  calibration: { bin: number; predicted: number; observed: number; count: number }[]
}

export interface FeatureImportance {
  feature: string
  label: string
  gain: number
  normalized: number
}

export interface ThresholdSim {
  threshold: number
  cost_false_negative: number
  cost_false_positive: number
  precision: number
  recall: number
  f1: number
  expected_cost: number
  missed_defects: number
  false_alarms: number
  is_current: boolean
}

/** Every WebSocket frame uses this envelope, on all three channels. */
export interface WSEnvelope<T = Record<string, unknown>> {
  channel: 'inspections' | 'machines' | 'alerts'
  event: string
  sequence: number
  timestamp: string | null
  payload: T
}

export interface LiveInspection {
  record_id: string
  inspected_at: string
  machine_id: string
  product_code: string
  batch_id: string
  shift: string
  defect_probability: number
  predicted_defect: number
  verdict: Verdict
  risk_band: RiskBand
  threshold_used: number
  inference_ms: number
  actual_defect: number | null
  top_factors: ContributingFactor[]
  recommendation: string
}

export interface MachineTick {
  machine_id: string
  machine_type: string
  line: string
  tool_wear_min: number
  tool_wear_pct: number
  hours_since_maintenance: number
  coolant_health_pct: number
  parts_produced: number
}
