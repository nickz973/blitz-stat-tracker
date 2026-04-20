"""Track whether participant survival data is known.

Revision ID: 0004_add_survival_known_to_participants
Revises: 0003_add_scrim_session_to_upload
Create Date: 2026-04-18 00:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004_add_survival_known_to_participants"
down_revision: str | None = "0003_add_scrim_session_to_upload"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("battle_participants") as batch_op:
        batch_op.add_column(
            sa.Column(
                "survival_known",
                sa.Boolean(),
                server_default=sa.false(),
                nullable=False,
            )
        )


def downgrade() -> None:
    with op.batch_alter_table("battle_participants") as batch_op:
        batch_op.drop_column("survival_known")
