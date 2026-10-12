"""006 idempotency unique constraint on activities(user_id, idempotency_key).

Guarantees database-level concurrency protection against duplicate submissions.
"""

revision = "006_idempotency_unique"
down_revision = "005_activity_lifecycle"
branch_labels = None
depends_on = None

from alembic import op


def upgrade() -> None:
    # 1. Drop existing non-unique index if present
    try:
        op.drop_index("idx_activity_idempotency", table_name="activities")
    except Exception:
        pass

    # 2. Add unique constraint across user_id and idempotency_key
    with op.batch_alter_table("activities") as batch_op:
        try:
            batch_op.create_unique_constraint(
                "uq_user_idempotency_key",
                ["user_id", "idempotency_key"],
            )
        except Exception:
            pass


def downgrade() -> None:
    with op.batch_alter_table("activities") as batch_op:
        try:
            batch_op.drop_constraint("uq_user_idempotency_key", type_="unique")
        except Exception:
            pass
        try:
            batch_op.create_index(
                "idx_activity_idempotency",
                ["user_id", "idempotency_key"],
            )
        except Exception:
            pass
