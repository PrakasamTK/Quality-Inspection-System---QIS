/** One typed function per backend route the UI actually uses. */

import { api, qs } from './client'
import type {
  Alert,
  ConfusionMatrix,
  ControlPoint,
  CostImpact,
  Curves,
  FeatureImportance,
  HeadlineMetrics,
  Inspection,
  InspectionDetail,
  Kpis,
  Machine,
  MachineCreate,
  MachineHealth,
  ModelInfo,
  Paginated,
  Prediction,
  RateByKey,
  Scoreboard,
  ThresholdSim,
  TrendPoint,
} from '../types/api'

// --- health -----------------------------------------------------------------
export const getHealth = () => api.get<{ status: string }>('/health')
export const getReadiness = () => api.get<any>('/health/ready')
export const getRuntimeStats = () => api.get<any>('/health/stats')

// --- analytics --------------------------------------------------------------
export const getKpis = (hours = 24) => api.get<Kpis>(`/analytics/kpis${qs({ hours })}`)
export const getScoreboard = (hours = 24) =>
  api.get<Scoreboard>(`/analytics/scoreboard${qs({ hours })}`)
export const getTrend = (hours = 24, bucket: 'hour' | 'day' = 'hour') =>
  api.get<TrendPoint[]>(`/analytics/trend${qs({ hours, bucket })}`)
export const getByMachine = (hours = 24) =>
  api.get<RateByKey[]>(`/analytics/by-machine${qs({ hours })}`)
export const getByShift = (hours = 24) =>
  api.get<RateByKey[]>(`/analytics/by-shift${qs({ hours })}`)
export const getByProduct = (hours = 24) =>
  api.get<RateByKey[]>(`/analytics/by-product${qs({ hours })}`)
export const getPareto = (hours = 24) => api.get<any[]>(`/analytics/pareto${qs({ hours })}`)
export const getControlChart = (hours = 72, bucket: 'hour' | 'day' = 'hour') =>
  api.get<ControlPoint[]>(`/analytics/control-chart${qs({ hours, bucket })}`)
export const getConfusionMatrix = (hours = 168) =>
  api.get<ConfusionMatrix>(`/analytics/confusion-matrix${qs({ hours })}`)
export const getCostImpact = (hours = 168, cost_fn = 10, cost_fp = 1) =>
  api.get<CostImpact>(`/analytics/cost-impact${qs({ hours, cost_fn, cost_fp })}`)

// --- machines ---------------------------------------------------------------
export const getMachines = () => api.get<Machine[]>('/machines')
export const getFleetHealth = (hours = 24) =>
  api.get<MachineHealth[]>(`/machines/health${qs({ hours })}`)
export const getMachineTrend = (id: string, hours = 24) =>
  api.get<TrendPoint[]>(`/machines/${id}/trend${qs({ hours })}`)
export const setMachineStatus = (id: string, status: string) =>
  api.patch<Machine>(`/machines/${id}/status`, { status })
export const createMachine = (payload: MachineCreate) => api.post<Machine>('/machines', payload)
export const updateMachine = (id: string, payload: Partial<MachineCreate>) =>
  api.put<Machine>(`/machines/${id}`, payload)
export const deleteMachine = (id: string) => api.del<{ message: string }>(`/machines/${id}`)
export const getKnownMachineTypes = () =>
  api.get<{ trained_on: string[]; note: string }>('/machines/types/known')

// --- inspections ------------------------------------------------------------
export const getInspections = (params: Record<string, any>) =>
  api.get<Paginated<Inspection>>(`/inspections${qs(params)}`)
export const getLatestInspections = (limit = 25) =>
  api.get<Inspection[]>(`/inspections/latest${qs({ limit })}`)
export const getInspection = (id: string) => api.get<InspectionDetail>(`/inspections/${id}`)
export const explainInspection = (id: string) => api.get<any>(`/inspections/${id}/explain`)
export const postGroundTruth = (id: string, actual_defect: number) =>
  api.patch<Inspection>(`/inspections/${id}/ground-truth`, { actual_defect })

// --- alerts -----------------------------------------------------------------
export const getAlerts = (params: Record<string, any>) =>
  api.get<Paginated<Alert>>(`/alerts${qs(params)}`)
export const getAlertSummary = (hours = 24) => api.get<any>(`/alerts/summary${qs({ hours })}`)
export const acknowledgeAlert = (id: string) =>
  api.post<Alert>(`/alerts/${id}/acknowledge`, { acknowledged_by: 'operator' })
export const acknowledgeAll = () =>
  api.post<{ message: string }>('/alerts/acknowledge-all', { acknowledged_by: 'operator' })

// --- model ------------------------------------------------------------------
export const getModelInfo = () => api.get<ModelInfo>('/model/info')
export const getHeadline = () => api.get<HeadlineMetrics>('/model/metrics/headline')
export const getMetrics = () => api.get<any>('/model/metrics')
export const getCurves = () => api.get<Curves>('/model/curves')
export const getTrainingCurve = () => api.get<any>('/model/training-curve')
export const getRobustness = () => api.get<any>('/model/robustness')
export const getFeatureImportance = (top = 18) =>
  api.get<FeatureImportance[]>(`/model/feature-importance${qs({ top })}`)
export const getThresholdSweep = (cost_fn = 10, cost_fp = 1) =>
  api.get<ThresholdSim[]>(`/model/threshold/sweep${qs({ cost_fn, cost_fp })}`)
export const simulateThreshold = (threshold: number, cost_fn = 10, cost_fp = 1) =>
  api.post<ThresholdSim>(`/model/threshold/simulate${qs({ cost_fn, cost_fp })}`, { threshold })

// --- prediction -------------------------------------------------------------
export const predict = (payload: Record<string, any>) => api.post<Prediction>('/predict', payload)

// --- simulation -------------------------------------------------------------
export const getSimStatus = () => api.get<any>('/simulation/status')
export const startSim = () => api.post<{ message: string }>('/simulation/start')
export const stopSim = () => api.post<{ message: string }>('/simulation/stop')
