"""002 calculation contract lineage — reproducibility columns on calculations
+ auth columns on users."""

revision = "002_calc_contract"
down_revision = "001_baseline"
branch_labels = None
depends_on = None

from alembic import op
import sqlalchemy as sa


def upgrade() -> None:
    for name, col in [
        ("factor_registry_version", sa.Column("factor_registry_version", sa.String(32), nullable=True)),
        ("factor_registry_hash", sa.Column("factor_registry_hash", sa.String(64), nullable=True)),
        ("input_hash", sa.Column("input_hash", sa.String(64), nullable=True)),
        ("output_hash", sa.Column("output_hash", sa.String(64), nullable=True)),
        ("random_seed", sa.Column("random_seed", sa.Float, nullable=True, server_default="42")),
        ("code_version", sa.Column("code_version", sa.String(32), nullable=True, server_default="1.3.0")),
    ]:
        try:
            op.add_column("calculations", col)
        except Exception:
            pass  # column already present (dev create_all databases)
    try:
        op.add_column("users", sa.Column("password_hash", sa.String(255), nullable=True))
    except Exception:
        pass
    try:
        op.add_column("users", sa.Column("role", sa.String(16), nullable=False, server_default="USER"))
    except Exception:
        pass


def downgrade() -> None:
    for name in ("code_version", "random_seed", "output_hash", "input_hash",
                 "factor_registry_hash", "factor_registry_version"):
        try:
            op.drop_column("calculations", name)
        except Exception:
            pass
    for name in ("role", "password_hash"):
        try:
            op.drop_column("users", name)
        except Exception:
            pass
