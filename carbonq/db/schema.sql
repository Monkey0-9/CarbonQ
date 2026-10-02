-- ============================================================================
-- CarbonLab (CarbonQ Core) PostgreSQL 16 DDL Schema Script
-- Aligned with ISO 14064-1, GHG Protocol Scope 3 & Adapted PCAF Data Quality
-- ============================================================================

CREATE TABLE IF NOT EXISTS users (
    id VARCHAR(36) PRIMARY KEY,
    email VARCHAR(255) UNIQUE NOT NULL,
    home_region VARCHAR(32) NOT NULL DEFAULT 'IN-KA',
    created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    is_active BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE INDEX IF NOT EXISTS idx_users_email ON users(email);

CREATE TABLE IF NOT EXISTS emission_factors (
    id VARCHAR(64) PRIMARY KEY,
    category VARCHAR(32) NOT NULL,
    subcategory VARCHAR(64) NOT NULL,
    region VARCHAR(32) NOT NULL DEFAULT 'IN-NAT',
    co2e_factor DOUBLE PRECISION NOT NULL,
    primary_unit VARCHAR(32) NOT NULL,
    uncertainty_pct DOUBLE PRECISION NOT NULL,
    source_authority VARCHAR(255) NOT NULL,
    version VARCHAR(32) NOT NULL,
    valid_from DATE NOT NULL DEFAULT DATE '2024-01-01',
    valid_to DATE,
    created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_factors_lookup ON emission_factors(category, subcategory, region, version);

CREATE TABLE IF NOT EXISTS activities (
    id VARCHAR(36) PRIMARY KEY,
    user_id VARCHAR(36) NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    activity_date DATE NOT NULL,
    category VARCHAR(32) NOT NULL,
    activity_type VARCHAR(64) NOT NULL,
    raw_quantity DOUBLE PRECISION NOT NULL,
    raw_unit VARCHAR(32) NOT NULL,
    normalized_quantity DOUBLE PRECISION NOT NULL,
    normalized_unit VARCHAR(32) NOT NULL,
    factor_id VARCHAR(64) NOT NULL REFERENCES emission_factors(id),
    quality_grade VARCHAR(32) NOT NULL DEFAULT 'tier1_self_reported',
    created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_user_activity_date ON activities(user_id, activity_date);

CREATE TABLE IF NOT EXISTS calculations (
    id VARCHAR(36) PRIMARY KEY,
    user_id VARCHAR(36) NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    calculation_date DATE NOT NULL,
    baseline_co2e DOUBLE PRECISION NOT NULL,
    baseline_std_error DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    ml_residual_raw DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    ml_residual_bounded DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    final_hybrid_co2e DOUBLE PRECISION NOT NULL,
    model_version VARCHAR(64) NOT NULL DEFAULT 'hybrid-lgb-cqr-v1.3',
    created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_user_calc_date UNIQUE (user_id, calculation_date)
);

CREATE INDEX IF NOT EXISTS idx_calcs_user_date ON calculations(user_id, calculation_date);

CREATE TABLE IF NOT EXISTS conformal_intervals (
    id VARCHAR(36) PRIMARY KEY,
    calculation_id VARCHAR(36) NOT NULL UNIQUE REFERENCES calculations(id) ON DELETE CASCADE,
    significance_alpha DOUBLE PRECISION NOT NULL DEFAULT 0.100,
    coverage_confidence DOUBLE PRECISION NOT NULL DEFAULT 90.00,
    lower_bound DOUBLE PRECISION NOT NULL,
    upper_bound DOUBLE PRECISION NOT NULL,
    interval_width DOUBLE PRECISION NOT NULL,
    conformal_score_q DOUBLE PRECISION NOT NULL DEFAULT 0.0
);

CREATE TABLE IF NOT EXISTS shap_attributions (
    id VARCHAR(36) PRIMARY KEY,
    calculation_id VARCHAR(36) NOT NULL REFERENCES calculations(id) ON DELETE CASCADE,
    feature_name VARCHAR(128) NOT NULL,
    feature_value DOUBLE PRECISION NOT NULL,
    attribution_kg DOUBLE PRECISION NOT NULL,
    direction VARCHAR(8) NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_shap_calc ON shap_attributions(calculation_id);

CREATE TABLE IF NOT EXISTS whatif_scenarios (
    id VARCHAR(36) PRIMARY KEY,
    calculation_id VARCHAR(36) NOT NULL REFERENCES calculations(id) ON DELETE CASCADE,
    scenario_name VARCHAR(128) NOT NULL,
    baseline_co2e DOUBLE PRECISION NOT NULL,
    scenario_co2e DOUBLE PRECISION NOT NULL,
    delta_co2e DOUBLE PRECISION NOT NULL,
    percentage_change DOUBLE PRECISION NOT NULL,
    created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS audit_logs (
    id VARCHAR(36) PRIMARY KEY,
    calculation_id VARCHAR(36) NOT NULL REFERENCES calculations(id) ON DELETE CASCADE,
    computation_hash VARCHAR(64) NOT NULL,
    payload_json TEXT NOT NULL,
    created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_audit_calc ON audit_logs(calculation_id);
