"""005 activity lifecycle — provenance, individual co2e, idempotency, soft-delete, and audit trail."""

revision = "005_activity_lifecycle"
down_revision = "004_ood_fields"
branch_labels = None
depends_on = None

from alembic import op
import sqlalchemy as sa


def upgrade() -> None:
    # 1. Add lifecycle columns to activities table
    activity_cols = [
        ("location", sa.Column("location", sa.String(128), nullable=True, server_default="Bengaluru, IN")),
        ("source", sa.Column("source", sa.String(64), nullable=True, server_default="sensor_telemetry")),
        ("co2e_kg", sa.Column("co2e_kg", sa.Float, nullable=False, server_default="0.0")),
        ("uncertainty_kg", sa.Column("uncertainty_kg", sa.Float, nullable=False, server_default="0.0")),
        ("uncertainty_pct", sa.Column("uncertainty_pct", sa.Float, nullable=False, server_default="0.0")),
        ("factor_version", sa.Column("factor_version", sa.String(32), nullable=True)),
        ("factor_source", sa.Column("factor_source", sa.String(255), nullable=True)),
        ("calculation_engine_version", sa.Column("calculation_engine_version", sa.String(32), nullable=True, server_default="1.3.0")),
        ("idempotency_key", sa.Column("idempotency_key", sa.String(64), nullable=True)),
        ("is_deleted", sa.Column("is_deleted", sa.Boolean, nullable=False, server_default=sa.text("false"))),
        ("deleted_at", sa.Column("deleted_at", sa.DateTime, nullable=True)),
        ("updated_at", sa.Column("updated_at", sa.DateTime, nullable=True, server_default=sa.text("'2026-01-01 00:00:00'"))),
    ]
    for name, col in activity_cols:
        try:
            op.add_column("activities", col)
        except Exception:
            pass  # already present

    # 2. Add idempotency index
    try:
        op.create_index("idx_activity_idempotency", "activities", ["user_id", "idempotency_key"])
    except Exception:
        pass

    # 3. Create activity_audit_logs table
    try:
        op.create_table(
            "activity_audit_logs",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("activity_id", sa.String(36), sa.ForeignKey("activities.id", ondelete="CASCADE"), nullable=False, index=True),
            sa.Column("user_id", sa.String(36), nullable=False, index=True),
            sa.Column("action", sa.String(32), nullable=False),
            sa.Column("old_values", sa.JSON, nullable=True),
            sa.Column("new_values", sa.JSON, nullable=True),
            sa.Column("factor_id", sa.String(64), nullable=True),
            sa.Column("engine_version", sa.String(32), nullable=True, server_default="1.3.0"),
            sa.Column("created_at", sa.DateTime, nullable=False, server_default=sa.func.now()),
        )
    except Exception:
        pass


def downgrade() -> None:
    try:
        op.drop_table("activity_audit_logs")
    except Exception:
        pass
    try:
        op.drop_index("idx_activity_idempotency", table_name="activities")
    except Exception:
        pass
    for name in (
        "location", "source", "co2e_kg", "uncertainty_kg", "uncertainty_pct",
        "factor_version", "factor_source", "calculation_engine_version",
        "idempotency_key", "is_deleted", "deleted_at", "updated_at"
    ):
        try:
            op.drop_column("activities", name)
        except Exception:
            pass
