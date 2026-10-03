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

export interface FactorRegistryResponse {
  registry_hash: string;
  total_factors: number;
  standards: string[];
  factors: EmissionFactorMetadata[];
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