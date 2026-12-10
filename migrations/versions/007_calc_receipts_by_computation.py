"""007 key calculation receipts by computation_id, not calendar date.

A calculation is an immutable audit receipt. Keying ``calculations`` by
``(user_id, calculation_date)`` made a second calculation on the same day
overwrite the first, destroying its conformal intervals, SHAP drivers, and
replay inputs. The primary key (``id`` / ``computation_id``) is the correct
identity; the date is only a lookup dimension.

Revision ID: 007_calc_receipts
Revises: 006_idempotency_unique
"""

import sqlalchemy as sa
from alembic import op

revision = "007_calc_receipts"
down_revision = "006_idempotency_unique"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    unique_names = {uc["name"] for uc in inspector.get_unique_constraints("calculations")}
    if "uq_user_calc_date" in unique_names:
        with op.batch_alter_table("calculations") as batch_op:
            batch_op.drop_constraint("uq_user_calc_date", type_="unique")

    index_names = {ix["name"] for ix in inspector.get_indexes("calculations")}
    if "idx_user_calc_date" not in index_names:
        with op.batch_alter_table("calculations") as batch_op:
            batch_op.create_index("idx_user_calc_date", ["user_id", "calculation_date"])


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    index_names = {ix["name"] for ix in inspector.get_indexes("calculations")}
    if "idx_user_calc_date" in index_names:
        with op.batch_alter_table("calculations") as batch_op:
            batch_op.drop_index("idx_user_calc_date")

    unique_names = {uc["name"] for uc in inspector.get_unique_constraints("calculations")}
    if "uq_user_calc_date" not in unique_names:
        # Downgrade can only succeed when no two receipts share a calendar day.
        with op.batch_alter_table("calculations") as batch_op:
            batch_op.create_unique_constraint("uq_user_calc_date", ["user_id", "calculation_date"])
