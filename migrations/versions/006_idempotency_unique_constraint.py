"""006 idempotency unique constraint on activities(user_id, idempotency_key).

Guarantees database-level concurrency protection against duplicate submissions.
"""

revision = "006_idempotency_unique"
down_revision = "005_activity_lifecycle"
branch_labels = None
depends_on = None

from alembic import op
import sqlalchemy as sa


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_indexes = {ix["name"] for ix in inspector.get_indexes("activities")}
    if "idx_activity_idempotency" in existing_indexes:
        op.drop_index("idx_activity_idempotency", table_name="activities")

    existing_constraints = {
        uc["name"] for uc in inspector.get_unique_constraints("activities")
    }
    if "uq_user_idempotency_key" not in existing_constraints:
        with op.batch_alter_table("activities") as batch_op:
            batch_op.create_unique_constraint(
                "uq_user_idempotency_key",
                ["user_id", "idempotency_key"],
            )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_constraints = {
        uc["name"] for uc in inspector.get_unique_constraints("activities")
    }
    with op.batch_alter_table("activities") as batch_op:
        if "uq_user_idempotency_key" in existing_constraints:
            batch_op.drop_constraint("uq_user_idempotency_key", type_="unique")
        existing_indexes = {ix["name"] for ix in inspector.get_indexes("activities")}
        if "idx_activity_idempotency" not in existing_indexes:
            batch_op.create_index(
                "idx_activity_idempotency",
                ["user_id", "idempotency_key"],
            )
