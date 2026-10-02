/**
 * CarbonLab Enterprise Domain & Data Types
 * Strict typing across physical emission factors, GUM analytical uncertainties,
 * conformal quantile prediction bounds, TreeSHAP attributions, and activity streams.
 */

export type EmissionScope = 'Scope 1' | 'Scope 2' | 'Scope 3';
export type QualityGrade = 'tier1_self_reported' | 'tier2_receipt_verified' | 'tier3_sensor_telemetry';
export type ActivityCategory = 'transport' | 'electricity' | 'food' | 'waste' | 'consumption';

export interface ActivityItem {
  id: string;
  category: ActivityCategory;
  activity_type: string;
  quantity: number;
  unit: string;
  quality_grade: QualityGrade;
  timestamp?: string;
  location?: string;
}

export interface EmissionFactorMetadata {
  id: string;
  category: ActivityCategory;
  scope: EmissionScope;
  co2e_factor: number;
  primary_unit: string;
  uncertainty_pct: number;
  source_authority: string;
  version: string;
  effective_period?: string;
  last_verified?: string;
}

export interface ConformalUncertainty {
  lower_bound: number;
  upper_bound: number;
  confidence_level: number;
  method: 'CQR' | 'split_conformal';
}

export interface TreeSHAPDriver {
  feature: string;
  attribution_kg: number;
  direction: 'positive' | 'negative';
}

export interface CalculationContract {
  computation_id: string;
  user_id: string;
  calculation_date: string;
  region: string;
  metrics: {
    baseline_co2e: number;
    baseline_std_error: number;
    ml_residual_applied: number;
    final_hybrid_co2e: number;
  };
  category_breakdown: Record<ActivityCategory, { co2e: number; percentage: number }>;
  conformal_uncertainty: ConformalUncertainty;
  shap_drivers: TreeSHAPDriver[];
  registry_hash: string;
}

export interface CounterfactualScenario {
  baseline_kg: number;
  scenario_kg: number;
  absolute_abatement_kg: number;
  percentage_abatement: number;
  assumptions: string[];
}
