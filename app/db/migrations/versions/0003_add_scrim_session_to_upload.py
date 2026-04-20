"""Add scrim session link to replay uploads.

Revision ID: 0003_add_scrim_session_to_upload
Revises: 0002_add_parser_metadata
Create Date: 2026-04-18 00:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003_add_scrim_session_to_upload"
down_revision: str | None = "0002_add_parser_metadata"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("replay_uploads") as batch_op:
        batch_op.add_column(sa.Column("scrim_session_id", sa.String(length=36), nullable=True))
        batch_op.create_foreign_key(
            "fk_replay_uploads_scrim_session_id",
            "scrim_sessions",
            ["scrim_session_id"],
            ["id"],
        )


def downgrade() -> None:
    with op.batch_alter_table("replay_uploads") as batch_op:
        batch_op.drop_constraint(
            "fk_replay_uploads_scrim_session_id",
            type_="foreignkey",
        )
        batch_op.drop_column("scrim_session_id")
