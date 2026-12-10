/**
 * CarbonQ domain types.
 *
 * Mirrors carbonq/schemas/contracts.py and the /api/v1/factors payload.
 * Field names and optionality follow the Pydantic models exactly, so a
 * contract change on the backend surfaces here as a type error.
 */

export type EmissionScope = 'Scope 1' | 'Scope 2' | 'Scope 3';
export type QualityGrade = 'tier1_self_reported' | 'tier2_receipt_verified' | 'tier3_sensor_telemetry';
export type ActivityCategory = 'transport' | 'electricity' | 'food' | 'waste' | 'consumption';

export interface ActivityItemInput {
  category: ActivityCategory;
  activity_type: string;
  quantity: number;
  unit: string;
  quality_grade?: QualityGrade;
}

export interface OperationalContext {
  ambient_temp_c?: number;
  congestion_index?: number;
  co_occupants?: number;
  stratum?: number;
}

export interface CategorySummary {
  co2e: number;
  percentage: number;
}

export interface ComputationMetrics {
  baseline_co2e: number;
  baseline_std_error: number | null;
  ml_residual_applied: number;
  final_hybrid_co2e: number;
}

export interface ConformalUncertainty {
  lower_bound: number;
  upper_bound: number;
  confidence_level: number;
  interval_width: number | null;
}

export interface ShapDriver {
  feature: string;
  attribution_kg: number;
  direction: 'positive' | 'negative';
}

export interface FactorProvenance {
  category: string;
  factor_id: string;
  authority: string;
  version: string;
  scope: string;
  co2e_factor: number | null;
  citation: string | null;
}

export interface CalculationContract {
  computation_id: string;
  user_id: string;
  calculation_date: string;
  region: string;
  metrics: ComputationMetrics;
  category_breakdown: Record<string, CategorySummary>;
  conformal_uncertainty: ConformalUncertainty;
  shap_drivers: ShapDriver[];
  provenance: FactorProvenance[];
  computation_hash: string | null;
}

export interface EmissionFactorMetadata {
  id: string;
  category: string;
  subcategory: string;
  scope: EmissionScope;
  co2e_factor: number;
  primary_unit: string;
  uncertainty_pct: number;
  source_authority: string;
  version: string;
  description: string;
  valid_from: string | null;
  valid_to: string | null;
}

export interface LiveMarginalGridFactor {
  factor_kg_per_kwh: number;
  provenance: string;
  region: string;
  as_of: number;
  source: string;
}

export interface FactorRegistryResponse {
  registry_hash: string;
  total_factors: number;
  standards: string[];
  factors: EmissionFactorMetadata[];
  live_marginal_grid_factor?: LiveMarginalGridFactor;
  global_regional_grid_factors_kg_per_kwh?: Record<string, number>;
}

export interface WhatIfModification {
  original_category?: string;
  original_type: string;
  target_type: string;
  quantity: number;
  unit?: string;
}

export interface WhatIfResponse {
  calculation_id: string | null;
  current_emissions_kg: number;
  scenario_emissions_kg: number;
  absolute_reduction_kg: number;
  percentage_reduction: number;
  factor_provenance_citations: string[];
}

export type GuardrailStatus =
  | 'passed'
  | 'failed_hallucination_detected'
  | 'fallback'
  | 'fallback_engaged';

export interface AssistantChatResponse {
  response_text: string;
  guardrail_status: GuardrailStatus;
  latency_seconds: number;
  fallback_engaged: boolean;
  verified_numbers_count: number;
  grounded_numbers_sample: number[];
}

export interface SingleActivityCreateRequest {
  user_id?: string;
  activity_date: string;
  category: ActivityCategory;
  activity_type: string;
  quantity: number;
  unit: string;
  quality_grade?: QualityGrade;
  factor_id?: string;
  location?: string;
  source?: string;
  idempotency_key?: string;
}

export interface ActivityUpdateRequest {
  category?: ActivityCategory;
  activity_type?: string;
  quantity?: number;
  unit?: string;
  factor_id?: string;
  location?: string;
  source?: string;
  quality_grade?: QualityGrade;
}

export interface ActivityRecord {
  id: string;
  user_id: string;
  activity_date: string;
  category: ActivityCategory;
  activity_type: string;
  raw_quantity: number;
  raw_unit: string;
  normalized_quantity: number;
  normalized_unit: string;
  factor_id: string;
  quality_grade: string;
  location?: string;
  source?: string;
  co2e_kg: number;
  uncertainty_kg: number;
  uncertainty_pct: number;
  factor_version?: string;
  factor_source?: string;
  calculation_engine_version?: string;
  idempotency_key?: string;
  is_deleted: boolean;
  created_at: string;
  updated_at: string;
}

export interface ActivityAuditLog {
  id: string;
  activity_id: string;
  user_id: string;
  action: string;
  old_values?: Record<string, unknown>;
  new_values?: Record<string, unknown>;
  factor_id?: string;
  engine_version?: string;
  created_at: string;
}

export interface ActivityPreviewRequest {
  category: string;
  activity_type: string;
  quantity: number;
  unit: string;
  factor_id?: string;
  location?: string;
}

export interface ActivityPreviewResponse {
  category: string;
  activity_type: string;
  raw_quantity: number;
  raw_unit: string;
  normalized_quantity: number;
  normalized_unit: string;
  factor_id: string;
  factor_value: number;
  authority: string;
  region: string;
  version: string;
  uncertainty_pct: number;
  co2e_kg: number;
  uncertainty_kg: number;
  trace_equation: string;
  calculation_engine_version: string;
}

export interface ActivityListResponse {
  items: ActivityRecord[];
  total: number;
  limit: number;
  offset: number;
}

export interface ForecastHistoricalPoint {
  date: string;
  co2e: number;
  data_quality: 'observed' | 'imputed_mean' | 'reference_prior';
  is_imputed: boolean;
  observed_co2e?: number | null;
}

export interface ForecastPoint {
  date: string;
  horizon: number;
  predicted_co2e: number;
  lower_bound: number;
  upper_bound: number;
  interval_width: number;
}

export interface SevenDayForecastResponse {
  status: string;
  user_id: string;
  origin_date: string;
  horizon_days: number;
  model_version: string;
  confidence_level: number;
  nominal_coverage_pct: number;
  data_source: string;
  cumulative_projected_co2e: number;
  cold_start_warning?: boolean;
  prior_version?: string;
  prior_citation?: string;
  history_coverage_pct?: number;
  historical: ForecastHistoricalPoint[];
  forecast: ForecastPoint[];
  freshness_timestamp: string;
}

export interface HorizonMetrics {
  forecast_mae: number;
  forecast_rmse: number;
  persistence_mae: number;
  rolling7_mae: number;
  coverage_pct: number;
  interval_width_kg: number;
  sample_count: number;
}

export interface ForecastEvaluationResponse {
  evaluation_timestamp: string;
  model_version: string;
  dataset_name: string;
  dataset_sha256: string;
  evaluation_period: string;
  evaluated_sample_count: number;
  evaluated_personas_count: number;
  nominal_coverage_pct: number;
  empirical_coverage_pct: number;
  mean_interval_width_kg: number;
  validation_status: string;
  overall_models: {
    carbonq_forecast_cqr: {
      mae_kg: number;
      rmse_kg: number;
      wape_pct: number;
      empirical_coverage_pct: number;
      mean_interval_width_kg: number;
    };
    persistence_naive_baseline: {
      mae_kg: number;
      rmse_kg: number;
      wape_pct: number;
    };
    rolling_7d_mean_baseline: {
      mae_kg: number;
      rmse_kg: number;
      wape_pct: number;
    };
  };
  relative_advantage: {
    mae_reduction_vs_persistence_pct: number;
    mae_reduction_vs_rolling7_pct: number;
  };
  by_horizon: Record<string, HorizonMetrics>;
  duration_seconds: number;
}

export interface CalculationReceiptItem {
  calculation_id: string;
  activity_category: string;
  activity_type: string;
  raw_quantity: number;
  raw_unit: string;
  normalized_quantity: number;
  normalized_unit: string;
  factor_id: string;
  factor_version: string;
  source_authority: string;
  factor_value: number;
  co2e_kg: number;
  uncertainty_pct: number;
}

export interface CalculationReceipt {
  calculation_id: string;
  user_id: string;
  calculation_date: string;
  engine_version: string;
  formula: string;
  baseline_kgco2e: number;
  ml_residual_applied: number;
  final_kgco2e: number;
  conformal_90_interval: number[];
  input_hash: string;
  output_hash: string;
  created_at: string;
  activities: CalculationReceiptItem[];
  status: string;
}

export interface ReplayResult {
  calculation_id: string;
  reproduced: boolean;
  status: string;
  original_baseline_kgco2e: number;
  replayed_baseline_kgco2e: number;
  original_final_kgco2e: number;
  replayed_final_kgco2e: number;
  arithmetic_delta_kgco2e: number;
  original_hash: string;
  replayed_hash: string;
  hash_match: boolean;
  timestamp: string;
}

export interface SLOMetricsResponse {
  status: string;
  api_availability_pct: number;
  p50_calculation_latency_ms: number;
  p95_calculation_latency_ms: number;
  p99_calculation_latency_ms: number;
  latency_sample_count: number;
  ood_detections_count: number;
  receipt_replay_consistency_pct: number;
  invariant_violations: number;
  blocked_assistant_outputs: number;
  active_factor_registry_version: string;
  active_factor_count: number;
  registry_sha256: string;
  active_model_version: string;
  data_quality_observed_pct: number;
  data_quality_receipt_verified_pct: number;
  data_quality_sensor_telemetry_pct: number;
  data_quality_imputed_pct: number;
  total_ledger_activities: number;
  total_calculations_audited: number;
  uptime_hours: number;
  timestamp: string;
}

export interface ReceiptSummaryItem {
  calculation_id: string;
  user_id: string;
  calculation_date: string;
  baseline_kgco2e: number;
  final_kgco2e: number;
  conformal_lower: number;
  conformal_upper: number;
  computation_hash: string;
  status: string;
  created_at: string;
}

export interface AuditLogItem {
  id: string;
  calculation_id: string;
  computation_hash: string;
  created_at: string;
}