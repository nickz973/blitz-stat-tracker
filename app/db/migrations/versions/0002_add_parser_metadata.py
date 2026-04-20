"""add parser metadata to battles

Revision ID: 0002_add_parser_metadata
Revises: 0001_initial_schema
Create Date: 2026-04-14 00:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002_add_parser_metadata"
down_revision: str | None = "0001_initial_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("battles", sa.Column("parser_name", sa.String(length=80), nullable=True))
    op.add_column("battles", sa.Column("parser_version", sa.String(length=80), nullable=True))


def downgrade() -> None:
    op.drop_column("battles", "parser_version")
    op.drop_column("battles", "parser_name")
