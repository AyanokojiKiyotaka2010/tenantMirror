import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"


def upgrade() -> None:
    op.add_column("environments", sa.Column("operations", sa.JSON))


def downgrade() -> None:
    op.drop_column("environments", "operations")
