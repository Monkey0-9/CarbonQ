"""
CarbonQ Canonical Pydantic v2 Structural Data Contracts
Implements immutable computation contracts and API request/response schemas.
Target Standard: ISO 14064-1, GHG Protocol Scope 3.
"""

from typing import Any, Dict, List, Literal, Optional
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, field_validator

# --- Metric & Category Sub-Schemas ---


class CategorySummary(BaseModel):
    co2e: float = Field(..., ge=0.0, description="Emissions in kg CO2e")
    percentage: float = Field(..., ge=0.0, le=100.0, description="Percentage of daily total")


class ComputationMetrics(BaseModel):
    baseline_co2e: float = Field(
        ..., ge=0.0, description="Deterministic baseline E_base in kg CO2e"
    )
    baseline_std_error: Optional[float] = Field(
        0.0, ge=0.0, description="Analytical propagated standard error"
    )
    ml_residual_applied: float = Field(..., description="Bounded ML residual applied in kg CO2e")
    final_hybrid_co2e: float = Field(
        ..., ge=0.0, description="Final hybrid emission estimate in kg CO2e"
    )
    calculation_tier: Optional[str] = Field(
        "hybrid_ml_residual",
        description="Execution tier (hybrid_ml_residual or deterministic_baseline_fallback)",
    )
    fallback_applied: Optional[bool] = Field(
        False, description="True if ML residual could not be computed and fallback was engaged"
    )


class ConformalUncertainty(BaseModel):
    lower_bound: float = Field(..., ge=0.0, description="Lower prediction bound (90% coverage)")
    upper_bound: float = Field(..., description="Upper prediction bound (90% coverage)")
    confidence_level: float = Field(0.90, description="Target coverage confidence level")
    interval_width: Optional[float] = Field(None, description="Width of prediction interval")

    @field_validator("upper_bound")
    @classmethod
    def validate_bounds(cls, v, info):
        lower = info.data.get("lower_bound", 0.0)
        if v < lower:
            raise ValueError(f"Upper bound ({v}) cannot be less than lower bound ({lower})")
        return v


class ShapDriver(BaseModel):
    feature: str = Field(..., description="Contextual feature name")
    attribution_kg: float = Field(..., description="Additive Shapley attribution in kg CO2e")
    direction: Literal["positive", "negative"] = Field(
        ..., description="Impact direction on emissions"
    )


class FactorProvenance(BaseModel):
    category: str = Field(..., description="Activity category")
    factor_id: str = Field(..., description="Certified factor unique identifier")
    authority: str = Field(..., description="Issuing scientific/governmental authority")
    version: str = Field(..., description="Version identifier")
    scope: Optional[str] = Field("Scope 3", description="GHG Protocol scope classification")
    co2e_factor: Optional[float] = Field(None, description="Factor value per unit")
    citation: Optional[str] = Field(None, description="Formal audit citation string")


class ReconstructedChannelEstimate(BaseModel):
    """One advisory neural reconstruction of an unreported activity channel."""

    model_config = ConfigDict(extra="forbid")

    channel: str = Field(..., description="Canonical activity channel identifier")
    label: str = Field(..., description="Human-readable channel name")
    reconstructed_quantity: float = Field(..., ge=0.0, description="Reconstructed quantity")
    unit: str = Field(..., description="Physical unit of the reconstructed quantity")
    ef_kg_per_unit: float = Field(..., ge=0.0, description="Emission factor applied")
    kg_co2e: float = Field(..., ge=0.0, description="Advisory kg CO2e (excluded from totals)")


class DataCompleteness(BaseModel):
    """Data-quality disclosure for unreported channels (ISO 14064-1 style).

    These estimates are advisory: they are deliberately excluded from
    ``baseline_co2e`` and ``final_hybrid_co2e`` so that a model guess can never
    inflate an audited footprint.
    """

    model_config = ConfigDict(extra="forbid")

    model_loaded: bool = Field(..., description="True when a trained checkpoint was used")
    model_version: str = Field(..., description="Checkpoint registry identifier")
    channels_reported: List[str] = Field(..., description="Channels present in this calculation")
    channels_not_reported: List[str] = Field(..., description="Channels reconstructed or skipped")
    coverage_pct: float = Field(..., ge=0.0, le=100.0, description="Reported channel coverage")
    estimated_unreported_kg_co2e: float = Field(
        ..., ge=0.0, description="Advisory kg CO2e attributable to unreported channels"
    )
    reconstructions: List[ReconstructedChannelEstimate] = Field(default_factory=list)
    suppression_reason: Optional[str] = Field(
        None, description="Why estimation was withheld (missing checkpoint, FAR_OOD)"
    )
    advisory_notice: str = Field(..., description="Mandatory disclosure text for consumers")


# --- Primary Immutable Contract ---


class ImmutableCarbonComputationContract(BaseModel):
    """
    Canonical immutable contract exchanged between calculation backend,
    persistence layer, REST API, and local AI reasoning adapter.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    computation_id: str = Field(default_factory=lambda: str(uuid4()))
    user_id: str
    calculation_date: str
    region: str = Field("IN-NAT", description="Region code (e.g. IN-KA, IN-DL, IN-NAT)")
    metrics: ComputationMetrics
    category_breakdown: Dict[str, CategorySummary]
    conformal_uncertainty: ConformalUncertainty
    shap_drivers: List[ShapDriver]
    provenance: List[FactorProvenance]
    data_completeness: Optional[DataCompleteness] = Field(
        None,
        description=(
            "Advisory neural reconstruction of unreported activity channels. "
            "Excluded from baseline_co2e and final_hybrid_co2e by construction."
        ),
    )
    computation_hash: Optional[str] = None
    engine_version: Optional[str] = Field(
        "1.3.0", description="Canonical computation engine semantic version"
    )
    model_version: Optional[str] = Field(
        "hybrid-lgbm-residual:v1.3.0", description="Model checkpoint registry identifier"
    )
    factor_hash: Optional[str] = Field(
        None, description="SHA-256 hash of active emission factor registry snapshot"
    )
    input_hash: Optional[str] = Field(
        None, description="SHA-256 hash of normalized activity inputs"
    )
    ood_status: Optional[str] = Field(
        "IN_DISTRIBUTION",
        description="Input distribution status: IN_DISTRIBUTION, NEAR_OOD, FAR_OOD",
    )
    ood_score: Optional[float] = Field(
        0.0, description="Mahalanobis / manifold distance outlier score"
    )
    raw_activities: Optional[List[Dict[str, Any]]] = Field(
        None, description="Immutable normalized input activities for deterministic replay"
    )
    context: Optional[Dict[str, Any]] = Field(
        None, description="Operational and ambient context factors"
    )


# --- Ingestion & Scenario Request/Response Schemas ---


class ActivityItemInput(BaseModel):
    category: Literal["transport", "electricity", "food", "waste", "consumption"]
    activity_type: str
    quantity: float = Field(..., ge=0.0, description="Raw reported quantity")
    unit: str = Field(..., description="Reported unit (e.g. km, miles, kWh, kg, day, item)")
    quality_grade: Literal[
        "tier1_self_reported", "tier2_receipt_verified", "tier3_sensor_telemetry"
    ] = "tier1_self_reported"
    factor_id: Optional[str] = None
    location: Optional[str] = "Bengaluru, IN"
    source: Optional[str] = "sensor_telemetry"
    idempotency_key: Optional[str] = None


class SingleActivityCreateRequest(BaseModel):
    user_id: Optional[str] = None
    activity_date: str = Field(..., description="Activity date format YYYY-MM-DD")
    category: Literal["transport", "electricity", "food", "waste", "consumption"]
    activity_type: str
    quantity: float = Field(..., ge=0.0, description="Raw reported quantity")
    unit: str = Field(..., description="Reported unit (e.g. km, miles, kWh, kg, day, item)")
    quality_grade: Literal[
        "tier1_self_reported", "tier2_receipt_verified", "tier3_sensor_telemetry"
    ] = "tier3_sensor_telemetry"
    factor_id: Optional[str] = None
    location: Optional[str] = "Bengaluru, IN"
    source: Optional[str] = "sensor_telemetry"
    idempotency_key: Optional[str] = None


class ActivityUpdateRequest(BaseModel):
    category: Optional[Literal["transport", "electricity", "food", "waste", "consumption"]] = None
    activity_type: Optional[str] = None
    quantity: Optional[float] = Field(None, ge=0.0)
    unit: Optional[str] = None
    factor_id: Optional[str] = None
    location: Optional[str] = None
    source: Optional[str] = None
    quality_grade: Optional[
        Literal["tier1_self_reported", "tier2_receipt_verified", "tier3_sensor_telemetry"]
    ] = None


class ActivityRecordResponse(BaseModel):
    id: str
    user_id: str
    activity_date: str
    category: str
    activity_type: str
    raw_quantity: float
    raw_unit: str
    normalized_quantity: float
    normalized_unit: str
    factor_id: str
    quality_grade: str
    location: Optional[str] = "Bengaluru, IN"
    source: Optional[str] = "sensor_telemetry"
    co2e_kg: float
    uncertainty_kg: float
    uncertainty_pct: float
    factor_version: Optional[str] = None
    factor_source: Optional[str] = None
    calculation_engine_version: Optional[str] = "1.3.0"
    idempotency_key: Optional[str] = None
    is_deleted: bool = False
    created_at: str
    updated_at: str


class ActivityAuditLogResponse(BaseModel):
    id: str
    activity_id: str
    user_id: str
    action: str
    old_values: Optional[Dict[str, Any]] = None
    new_values: Optional[Dict[str, Any]] = None
    factor_id: Optional[str] = None
    engine_version: Optional[str] = "1.3.0"
    created_at: str


class ActivityPreviewRequest(BaseModel):
    category: str
    activity_type: str
    quantity: float = Field(..., ge=0.0)
    unit: str
    factor_id: Optional[str] = None
    location: Optional[str] = "Bengaluru, IN"


class ActivityPreviewResponse(BaseModel):
    category: str
    activity_type: str
    raw_quantity: float
    raw_unit: str
    normalized_quantity: float
    normalized_unit: str
    factor_id: str
    factor_value: float
    authority: str
    region: str
    version: str
    uncertainty_pct: float
    co2e_kg: float
    uncertainty_kg: float
    trace_equation: str
    calculation_engine_version: str = "1.3.0"


class TripVectorInput(BaseModel):
    """Edge-compressed trip vector from the CarbonQ edge SDK."""

    mode: Literal["car", "metro", "two_wheeler"] = Field(..., description="Telematics travel mode")
    km: float = Field(..., ge=0.0, description="Dead-reckoned trip distance in km")
    avg_velocity_kmh: Optional[float] = Field(None, ge=0.0)
    idle_minutes: Optional[float] = Field(None, ge=0.0)
    ping_count: Optional[int] = Field(None, ge=2)
    missingness_mask: Optional[Dict[str, bool]] = Field(
        None, description="6-channel observed/missing flags in CWAE order"
    )

    @field_validator("missingness_mask")
    @classmethod
    def validate_mask_channels(cls, v):
        if v is None:
            return v
        from carbonq.edge.masks import validate_mask

        return validate_mask(v)


TRIP_MODE_ACTIVITY = {
    "car": ("transport", "car_petrol_compact"),
    "metro": ("transport", "metro_rail"),
    "two_wheeler": ("transport", "two_wheeler_ice"),
}


class BatchActivityRequest(BaseModel):
    user_id: str
    activity_date: str
    activities: List[ActivityItemInput] = Field(default_factory=list)
    trip_vectors: List[TripVectorInput] = Field(
        default_factory=list,
        description="Edge-compressed trip vectors (Roadmap #4); converted server-side.",
    )
    idempotency_key: Optional[str] = None


class OperationalContextInput(BaseModel):
    ambient_temp_c: float = Field(28.0, description="Ambient temperature in degrees Celsius")
    congestion_index: float = Field(1.0, ge=1.0, description="TomTom congestion ratio (>= 1.0)")
    co_occupants: int = Field(
        1, ge=1, description="Number of vehicle occupants or household co-inhabitants"
    )
    # Population stratum (1-4). Selecting the correct group lets the Mondrian
    # conformal calibrator return the sharpest interval with a valid per-group
    # coverage guarantee. Omit for the pooled calibration.
    stratum: Optional[int] = Field(
        None,
        ge=1,
        le=4,
        description="Population stratum used for group-conditional (Mondrian) conformal calibration",
    )
    ef_grid_marginal: Optional[float] = Field(
        None,
        ge=0.0,
        description="Live or regional marginal grid emission factor (kg CO2e/kWh)",
    )
    avg_velocity_kmh: Optional[float] = Field(
        None,
        ge=0.0,
        description="Telematics trip average velocity (km/h)",
    )
    idle_minutes: Optional[float] = Field(
        None,
        ge=0.0,
        description="Telematics trip idling duration (minutes)",
    )


class CalculateEmissionsRequest(BaseModel):
    user_id: str
    calculation_date: str
    region: Optional[str] = Field(
        None,
        description="Grid/country region code (e.g. IN-NAT, CN, US, GB, EU, GLOBAL)",
    )
    live_weather: bool = Field(
        False,
        description="When true, enrich ambient_temp_c from live Open-Meteo telemetry for region",
    )
    context: Optional[OperationalContextInput] = Field(
        default_factory=lambda: OperationalContextInput()
    )
    activities: Optional[List[ActivityItemInput]] = None


class WhatIfModification(BaseModel):
    original_category: Optional[str] = None
    original_type: str
    target_type: str
    quantity: float = Field(..., ge=0.0)
    unit: Optional[str] = None


class WhatIfRequest(BaseModel):
    calculation_id: Optional[str] = None
    baseline_co2e: Optional[float] = None
    modifications: List[WhatIfModification]


class WhatIfResponse(BaseModel):
    calculation_id: Optional[str] = None
    current_emissions_kg: float
    scenario_emissions_kg: float
    absolute_reduction_kg: float
    percentage_reduction: float
    factor_provenance_citations: List[str]


class AssistantChatRequest(BaseModel):
    calculation_id: Optional[str] = None
    contract: Optional[ImmutableCarbonComputationContract] = None
    user_message: str


class AssistantChatResponse(BaseModel):
    response_text: str
    guardrail_status: Literal[
        "passed", "failed_hallucination_detected", "fallback", "fallback_engaged"
    ]
    latency_seconds: float
    fallback_engaged: bool
    verified_numbers_count: int
    grounded_numbers_sample: List[float]


class CompoundScenarioItem(BaseModel):
    intervention_name: str
    category: str
    original_type: str
    target_type: str
    quantity: float = Field(..., ge=0.0)
    unit: Optional[str] = None


class CompoundScenarioRequest(BaseModel):
    calculation_id: Optional[str] = None
    baseline_co2e: Optional[float] = None
    interventions: List[CompoundScenarioItem]


class CompoundScenarioResponse(BaseModel):
    calculation_id: Optional[str] = None
    initial_emissions_kg: float
    compound_emissions_kg: float
    total_reduction_kg: float
    total_reduction_pct: float
    annualized_reduction_kg: float
    interventions_breakdown: List[Dict[str, Any]]
    provenance_citations: List[str]


class ActionableRecommendation(BaseModel):
    id: str
    title: str
    category: str
    action_type: str
    description: str
    current_activity: str
    recommended_activity: str
    daily_reduction_kg: float
    annual_reduction_kg: float
    reduction_pct: float
    feasibility: Literal["High", "Medium", "Low"]
    estimated_capex_tier: Literal["None", "Low", "Medium", "High"]
    estimated_annual_cost_saving_inr: float
    pareto_score: float
    provenance_citation: str


class RecommendationRequest(BaseModel):
    calculation_id: Optional[str] = None
    activities: Optional[List[ActivityItemInput]] = None
    baseline_co2e: Optional[float] = None


class RecommendationPlanResponse(BaseModel):
    calculation_id: Optional[str] = None
    current_daily_co2e: float
    current_annual_co2e: float
    recommendations: List[ActionableRecommendation]
    total_potential_reduction_kg: float
    total_potential_reduction_pct: float


class ForecastHistoricalPoint(BaseModel):
    date: str
    co2e: float
    data_quality: Literal["observed", "imputed_mean", "reference_prior"]
    is_imputed: bool
    observed_co2e: Optional[float] = None  # Backward-compatible alias


class ForecastPoint(BaseModel):
    date: str
    horizon: int
    predicted_co2e: float
    lower_bound: float
    upper_bound: float
    interval_width: float


class SevenDayForecastResponse(BaseModel):
    status: str
    user_id: str
    origin_date: str
    horizon_days: int
    model_version: str
    confidence_level: float
    nominal_coverage_pct: float
    data_source: str
    cumulative_projected_co2e: float
    cold_start_warning: bool = False
    prior_version: Optional[str] = None
    prior_citation: Optional[str] = None
    history_coverage_pct: float = 100.0
    historical: List[ForecastHistoricalPoint]
    forecast: List[ForecastPoint]
    freshness_timestamp: str
