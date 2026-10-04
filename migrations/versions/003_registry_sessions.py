"""003 registry + sessions — model_versions, model_predictions,
calculation_inputs/outputs, uncertainty_intervals, audit_events,
assistant_sessions/messages."""

revision = "003_registry_sessions"
down_revision = "002_calc_contract"
branch_labels = None
depends_on = None

from alembic import op
import sqlalchemy as sa


def _create(table: str, *cols) -> None:
    try:
        op.create_table(table, *cols)
    except Exception:
        pass  # already present (dev create_all databases)


def upgrade() -> None:
    _create(
        "calculation_inputs",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("calculation_id", sa.String(36), sa.ForeignKey("calculations.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("category", sa.String(32), nullable=False),
        sa.Column("activity_type", sa.String(64), nullable=False),
        sa.Column("raw_quantity", sa.Float, nullable=False),
        sa.Column("raw_unit", sa.String(32), nullable=False),
        sa.Column("normalized_quantity", sa.Float, nullable=False),
        sa.Column("normalized_unit", sa.String(32), nullable=False),
        sa.Column("factor_id", sa.String(64), nullable=True),
        sa.Column("created_at", sa.DateTime, nullable=False),
    )
    _create(
        "calculation_outputs",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("calculation_id", sa.String(36), sa.ForeignKey("calculations.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("output_name", sa.String(64), nullable=False),
        sa.Column("output_value", sa.Float, nullable=False),
        sa.Column("output_unit", sa.String(32), nullable=False, server_default="kg_co2e"),
        sa.Column("created_at", sa.DateTime, nullable=False),
    )
    _create(
        "model_versions",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("model_id", sa.String(64), nullable=False, index=True),
        sa.Column("model_version", sa.String(32), nullable=False),
        sa.Column("training_dataset_hash", sa.String(64), nullable=True),
        sa.Column("feature_schema_hash", sa.String(64), nullable=True),
        sa.Column("code_commit", sa.String(64), nullable=True),
        sa.Column("training_timestamp", sa.DateTime, nullable=True),
        sa.Column("metrics", sa.JSON, nullable=True),
        sa.Column("hyperparameters", sa.JSON, nullable=True),
        sa.Column("artifact_hash", sa.String(64), nullable=True),
        sa.Column("status", sa.String(32), nullable=False, server_default="staging"),
        sa.Column("created_at", sa.DateTime, nullable=False),
    )
    _create(
        "model_predictions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("calculation_id", sa.String(36), sa.ForeignKey("calculations.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("model_version_id", sa.String(64), sa.ForeignKey("model_versions.id"), nullable=True),
        sa.Column("residual_raw", sa.Float, nullable=False, server_default="0"),
        sa.Column("residual_bounded", sa.Float, nullable=False, server_default="0"),
        sa.Column("latency_ms", sa.Float, nullable=True),
        sa.Column("created_at", sa.DateTime, nullable=False),
    )
    _create(
        "uncertainty_intervals",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("calculation_id", sa.String(36), sa.ForeignKey("calculations.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("method", sa.String(32), nullable=False, server_default="cqr-mondrian"),
        sa.Column("lower_bound", sa.Float, nullable=False),
        sa.Column("upper_bound", sa.Float, nullable=False),
        sa.Column("confidence_level", sa.Float, nullable=False, server_default="0.9"),
        sa.Column("created_at", sa.DateTime, nullable=False),
    )
    _create(
        "audit_events",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("user_id", sa.String(36), nullable=True, index=True),
        sa.Column("action", sa.String(64), nullable=False),
        sa.Column("resource_type", sa.String(64), nullable=True),
        sa.Column("resource_id", sa.String(64), nullable=True),
        sa.Column("request_id", sa.String(64), nullable=True),
        sa.Column("detail", sa.JSON, nullable=True),
        sa.Column("created_at", sa.DateTime, nullable=False),
    )
    _create(
        "assistant_sessions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("calculation_id", sa.String(36), sa.ForeignKey("calculations.id", ondelete="SET NULL"), nullable=True),
        sa.Column("created_at", sa.DateTime, nullable=False),
    )
    _create(
        "assistant_messages",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("session_id", sa.String(36), sa.ForeignKey("assistant_sessions.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("role", sa.String(16), nullable=False),
        sa.Column("content", sa.Text, nullable=False),
        sa.Column("guardrail_status", sa.String(32), nullable=True),
        sa.Column("created_at", sa.DateTime, nullable=False),
    )


def downgrade() -> None:
    for table in ("assistant_messages", "assistant_sessions", "audit_events",
                  "uncertainty_intervals", "model_predictions", "model_versions",
                  "calculation_outputs", "calculation_inputs"):
        try:
            op.drop_table(table)
        except Exception:
            pass
