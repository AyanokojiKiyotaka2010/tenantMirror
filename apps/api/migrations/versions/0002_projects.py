import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"

TABLES = ["users", "sessions", "workspaces", "workspace_members", "projects", "environments"]


def ref(name: str, target: str, **kw) -> sa.Column:
    return sa.Column(name, sa.Uuid, sa.ForeignKey(target, ondelete="CASCADE"), nullable=False, index=True, **kw)


def upgrade() -> None:
    def key() -> sa.Column:
        return sa.Column("id", sa.Uuid, primary_key=True)

    def col(name: str, type_: sa.types.TypeEngine, **kw) -> sa.Column:
        return sa.Column(name, type_, nullable=kw.pop("nullable", False), **kw)

    op.create_table("users", key(), col("email", sa.String(254), unique=True), col("password_hash", sa.String(200)))
    op.create_table("sessions", col("token_hash", sa.String(64), primary_key=True), ref("user_id", "users.id"),
                    col("expires_at", sa.DateTime(timezone=True)))
    op.create_table("workspaces", key(), col("name", sa.String(100)))
    op.create_table("workspace_members", ref("workspace_id", "workspaces.id", primary_key=True),
                    ref("user_id", "users.id", primary_key=True))
    op.create_table("projects", key(), ref("workspace_id", "workspaces.id"), col("name", sa.String(100)),
                    col("archived", sa.Boolean))
    op.create_table("environments", key(), ref("project_id", "projects.id"), col("name", sa.String(100)),
                    col("kind", sa.String(20)), col("base_url", sa.String(500)), col("allowed_hosts", sa.JSON),
                    col("model", sa.JSON, nullable=True), col("model_version", sa.Integer))
    op.add_column("audit_events", sa.Column("user_id", sa.Uuid))
    op.add_column("audit_events", sa.Column("object_id", sa.Uuid))


def downgrade() -> None:
    op.drop_column("audit_events", "object_id")
    op.drop_column("audit_events", "user_id")
    for table in reversed(TABLES):
        op.drop_table(table)
