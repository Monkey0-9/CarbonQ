"""004 ood fields — ood_status and ood_score on calculations."""

revision = "004_ood_fields"
down_revision = "003_registry_sessions"
branch_labels = None
depends_on = None

from alembic import op
import sqlalchemy as sa


def upgrade() -> None:
    for name, col in [
        ("ood_status", sa.Column("ood_status", sa.String(32), nullable=True, server_default="IN_DISTRIBUTION")),
        ("ood_score", sa.Column("ood_score", sa.Float, nullable=True, server_default="0.0")),
    ]:
        try:
            op.add_column("calculations", col)
        except Exception:
            pass  # already present in dev/create_all


def downgrade() -> None:
    for name in ("ood_status", "ood_score"):
        try:
            op.drop_column("calculations", name)
        except Exception:
            pass
