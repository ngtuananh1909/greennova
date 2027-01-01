"""Drop legacy Django framework tables after FastAPI cutover verification.

Revision ID: 0003_drop_django_legacy
Revises: 0002_hopro_schema_hardening
Create Date: 2027-01-01 00:02:00.000000
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0003_drop_django_legacy"
down_revision: str | Sequence[str] | None = "0002_hopro_schema_hardening"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

DJANGO_LEGACY_TABLES = (
    "meet_user_groups",
    "meet_user_user_permissions",
    "auth_group_permissions",
    "auth_permission",
    "auth_group",
    "django_admin_log",
    "django_session",
    "django_content_type",
    "django_migrations",
)


def upgrade() -> None:
    bind = op.get_bind()
    cascade = " CASCADE" if bind.dialect.name == "postgresql" else ""
    for table_name in DJANGO_LEGACY_TABLES:
        op.execute(f"DROP TABLE IF EXISTS {table_name}{cascade}")


def downgrade() -> None:
    # Legacy Django tables are intentionally not recreated; restore from pre-cutover snapshot if ever needed.
    pass
