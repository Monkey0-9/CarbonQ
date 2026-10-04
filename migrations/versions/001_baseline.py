"""001 baseline — original 8 tables (users, emission_factors, activities,
calculations, conformal_intervals, shap_attributions, whatif_scenarios,
audit_logs) as shipped with create_all()."""

revision = "001_baseline"
down_revision = None
branch_labels = None
depends_on = None

from alembic import op
import sqlalchemy as sa


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("email", sa.String(255), nullable=False, unique=True, index=True),
        sa.Column("home_region", sa.String(32), nullable=False, server_default="IN-KA"),
        sa.Column("created_at", sa.DateTime, nullable=False),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default="1"),
    )
    op.create_table(
        "emission_factors",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("category", sa.String(32), nullable=False, index=True),
        sa.Column("subcategory", sa.String(64), nullable=False),
        sa.Column("region", sa.String(32), nullable=False, server_default="IN-NAT"),
        sa.Column("co2e_factor", sa.Float, nullable=False),
        sa.Column("primary_unit", sa.String(32), nullable=False),
        sa.Column("uncertainty_pct", sa.Float, nullable=False),
        sa.Column("source_authority", sa.String(255), nullable=False),
        sa.Column("version", sa.String(32), nullable=False),
        sa.Column("valid_from", sa.Date, nullable=False),
        sa.Column("valid_to", sa.Date, nullable=True),
        sa.Column("created_at", sa.DateTime, nullable=False),
    )
    op.create_table(
        "activities",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("activity_date", sa.Date, nullable=False, index=True),
        sa.Column("category", sa.String(32), nullable=False),
        sa.Column("activity_type", sa.String(64), nullable=False),
        sa.Column("raw_quantity", sa.Float, nullable=False),
        sa.Column("raw_unit", sa.String(32), nullable=False),
        sa.Column("normalized_quantity", sa.Float, nullable=False),
        sa.Column("normalized_unit", sa.String(32), nullable=False),
        sa.Column("factor_id", sa.String(64), sa.ForeignKey("emission_factors.id"), nullable=False),
        sa.Column("quality_grade", sa.String(32), nullable=False, server_default="tier1_self_reported"),
        sa.Column("created_at", sa.DateTime, nullable=False),
    )
    op.create_table(
        "calculations",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("calculation_date", sa.Date, nullable=False, index=True),
        sa.Column("baseline_co2e", sa.Float, nullable=False),
        sa.Column("baseline_std_error", sa.Float, nullable=False, server_default="0"),
        sa.Column("ml_residual_raw", sa.Float, nullable=False, server_default="0"),
        sa.Column("ml_residual_bounded", sa.Float, nullable=False, server_default="0"),
        sa.Column("final_hybrid_co2e", sa.Float, nullable=False),
        sa.Column("model_version", sa.String(64), nullable=False, server_default="hybrid-lgbm-residual:v1.3.0"),
        sa.Column("created_at", sa.DateTime, nullable=False),
        sa.UniqueConstraint("user_id", "calculation_date", name="uq_user_calc_date"),
    )
    op.create_table(
        "conformal_intervals",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("calculation_id", sa.String(36), sa.ForeignKey("calculations.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("significance_alpha", sa.Float, nullable=False, server_default="0.1"),
        sa.Column("coverage_confidence", sa.Float, nullable=False, server_default="90"),
        sa.Column("lower_bound", sa.Float, nullable=False),
        sa.Column("upper_bound", sa.Float, nullable=False),
        sa.Column("interval_width", sa.Float, nullable=False),
        sa.Column("conformal_score_q", sa.Float, nullable=False, server_default="0"),
    )
    op.create_table(
        "shap_attributions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("calculation_id", sa.String(36), sa.ForeignKey("calculations.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("feature_name", sa.String(128), nullable=False),
        sa.Column("feature_value", sa.Float, nullable=False),
        sa.Column("attribution_kg", sa.Float, nullable=False),
        sa.Column("direction", sa.String(8), nullable=False),
    )
    op.create_table(
        "whatif_scenarios",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("calculation_id", sa.String(36), sa.ForeignKey("calculations.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("scenario_name", sa.String(128), nullable=False),
        sa.Column("baseline_co2e", sa.Float, nullable=False),
        sa.Column("scenario_co2e", sa.Float, nullable=False),
        sa.Column("delta_co2e", sa.Float, nullable=False),
        sa.Column("percentage_change", sa.Float, nullable=False),
        sa.Column("created_at", sa.DateTime, nullable=False),
    )
    op.create_table(
        "audit_logs",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("calculation_id", sa.String(36), sa.ForeignKey("calculations.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("computation_hash", sa.String(64), nullable=False),
        sa.Column("payload_snapshot", sa.JSON, nullable=False),
        sa.Column("created_at", sa.DateTime, nullable=False),
    )


def downgrade() -> None:
    for table in ("audit_logs", "whatif_scenarios", "shap_attributions", "conformal_intervals",
                  "calculations", "activities", "emission_factors", "users"):
        op.drop_table(table)
