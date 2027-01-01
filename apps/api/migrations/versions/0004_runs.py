import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"


def upgrade() -> None:
    op.create_table(
        "runs", sa.Column("id", sa.Uuid, primary_key=True),
        sa.Column("environment_id", sa.Uuid, sa.ForeignKey("environments.id", ondelete="CASCADE"),
                  nullable=False, index=True),
        sa.Column("seed", sa.Integer().with_variant(sa.BigInteger, "postgresql"), nullable=False),
        sa.Column("per_type", sa.Integer, nullable=False), sa.Column("state", sa.String(30), nullable=False),
        sa.Column("model", sa.JSON, nullable=False), sa.Column("ledger", sa.JSON, nullable=False),
        sa.Column("token_hash", sa.String(64), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False))


def downgrade() -> None:
    op.drop_table("runs")
