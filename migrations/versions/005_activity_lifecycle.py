"""005 activity lifecycle — provenance, individual co2e, idempotency, soft-delete, and audit trail."""

revision = "005_activity_lifecycle"
down_revision = "004_ood_fields"
branch_labels = None
depends_on = None

from alembic import op
import sqlalchemy as sa


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_cols = {c["name"] for c in inspector.get_columns("activities")}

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
        if name not in existing_cols:
            op.add_column("activities", col)

    # 2. Add idempotency index
    existing_indexes = {ix["name"] for ix in inspector.get_indexes("activities")}
    if "idx_activity_idempotency" not in existing_indexes:
        op.create_index("idx_activity_idempotency", "activities", ["user_id", "idempotency_key"])

    # 3. Create activity_audit_logs table
    existing_tables = set(inspector.get_table_names())
    if "activity_audit_logs" not in existing_tables:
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


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = set(inspector.get_table_names())
    if "activity_audit_logs" in existing_tables:
        op.drop_table("activity_audit_logs")

    existing_indexes = {ix["name"] for ix in inspector.get_indexes("activities")}
    if "idx_activity_idempotency" in existing_indexes:
        op.drop_index("idx_activity_idempotency", table_name="activities")

    existing_cols = {c["name"] for c in inspector.get_columns("activities")}
    for name in (
        "location", "source", "co2e_kg", "uncertainty_kg", "uncertainty_pct",
        "factor_version", "factor_source", "calculation_engine_version",
        "idempotency_key", "is_deleted", "deleted_at", "updated_at"
    ):
        if name in existing_cols:
            op.drop_column("activities", name)
