"""Pydantic v2 contracts (spec 3.2)."""

from typing import Literal

from pydantic import BaseModel, Field


class Metrics(BaseModel):
    baseline_co2e: float = Field(ge=0)
    ml_residual_applied: float
    final_hybrid_co2e: float = Field(ge=0)


class CatSum(BaseModel):
    co2e: float = Field(ge=0)
    percentage: float = Field(ge=0, le=100)


class Uncertainty(BaseModel):
    lower_bound: float = Field(ge=0)
    upper_bound: float
    confidence_level: Literal[0.90] = 0.90


class Driver(BaseModel):
    feature: str
    attribution_kg: float
    direction: Literal["positive", "negative"]


class Prov(BaseModel):
    category: str
    factor_id: str
    authority: str
    version: str


class Contract(BaseModel):
    computation_id: str
    user_id: str
    calculation_date: str
    region: Literal["IN-KA", "IN-DL", "IN-NAT"] = "IN-KA"
    metrics: Metrics
    category_breakdown: dict[str, CatSum]
    conformal_uncertainty: Uncertainty
    shap_drivers: list[Driver]
    provenance: list[Prov]
