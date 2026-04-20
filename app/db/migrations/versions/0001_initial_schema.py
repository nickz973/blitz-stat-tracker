"""initial schema

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-04-14 00:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0001_initial_schema"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def timestamp_columns() -> tuple[sa.Column, sa.Column]:
    return (
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )


def upgrade() -> None:
    op.create_table(
        "players",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("nickname", sa.String(length=120), nullable=False),
        sa.Column("wargaming_account_id", sa.String(length=32), nullable=True),
        *timestamp_columns(),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_players_nickname"), "players", ["nickname"], unique=True)
    op.create_index(
        op.f("ix_players_wargaming_account_id"),
        "players",
        ["wargaming_account_id"],
        unique=True,
    )

    op.create_table(
        "teams",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("discord_guild_id", sa.String(length=32), nullable=True),
        *timestamp_columns(),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("discord_guild_id"),
    )

    op.create_table(
        "replay_uploads",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("team_id", sa.String(length=36), nullable=False),
        sa.Column("uploaded_by_discord_id", sa.String(length=32), nullable=True),
        sa.Column("original_filename", sa.String(length=255), nullable=False),
        sa.Column("storage_path", sa.String(length=500), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True),
        *timestamp_columns(),
        sa.ForeignKeyConstraint(["team_id"], ["teams.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_replay_uploads_status"), "replay_uploads", ["status"], unique=False)
    op.create_index(op.f("ix_replay_uploads_team_id"), "replay_uploads", ["team_id"], unique=False)

    op.create_table(
        "scrim_sessions",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("team_id", sa.String(length=36), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        *timestamp_columns(),
        sa.ForeignKeyConstraint(["team_id"], ["teams.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_scrim_sessions_team_id"), "scrim_sessions", ["team_id"], unique=False)

    op.create_table(
        "team_players",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("team_id", sa.String(length=36), nullable=False),
        sa.Column("player_id", sa.String(length=36), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column(
            "joined_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        *timestamp_columns(),
        sa.ForeignKeyConstraint(["player_id"], ["players.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["team_id"], ["teams.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("team_id", "player_id", name="uq_team_players_team_player"),
    )

    op.create_table(
        "battles",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("replay_upload_id", sa.String(length=36), nullable=False),
        sa.Column("scrim_session_id", sa.String(length=36), nullable=True),
        sa.Column("map_name", sa.String(length=120), nullable=True),
        sa.Column("battle_started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("result", sa.String(length=32), nullable=True),
        sa.Column("tier", sa.Integer(), nullable=True),
        sa.Column("game_mode", sa.String(length=80), nullable=True),
        *timestamp_columns(),
        sa.ForeignKeyConstraint(["replay_upload_id"], ["replay_uploads.id"]),
        sa.ForeignKeyConstraint(["scrim_session_id"], ["scrim_sessions.id"]),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "performance_scores",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("team_id", sa.String(length=36), nullable=False),
        sa.Column("player_id", sa.String(length=36), nullable=False),
        sa.Column("score", sa.Float(), nullable=False),
        sa.Column("damage_index", sa.Float(), nullable=False),
        sa.Column("survival_index", sa.Float(), nullable=False),
        sa.Column("spotting_index", sa.Float(), nullable=False),
        sa.Column("win_index", sa.Float(), nullable=False),
        sa.Column("consistency_index", sa.Float(), nullable=False),
        sa.Column("kill_index", sa.Float(), nullable=False),
        sa.Column("battles_counted", sa.Integer(), nullable=False),
        sa.Column("date_range_start", sa.DateTime(timezone=True), nullable=True),
        sa.Column("date_range_end", sa.DateTime(timezone=True), nullable=True),
        *timestamp_columns(),
        sa.ForeignKeyConstraint(["player_id"], ["players.id"]),
        sa.ForeignKeyConstraint(["team_id"], ["teams.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_performance_scores_player_id"),
        "performance_scores",
        ["player_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_performance_scores_team_id"),
        "performance_scores",
        ["team_id"],
        unique=False,
    )

    op.create_table(
        "battle_participants",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("battle_id", sa.String(length=36), nullable=False),
        sa.Column("player_id", sa.String(length=36), nullable=False),
        sa.Column("team_side", sa.String(length=32), nullable=True),
        sa.Column("tank_name", sa.String(length=120), nullable=True),
        sa.Column("tank_id", sa.String(length=32), nullable=True),
        sa.Column("tank_class", sa.String(length=32), nullable=True),
        sa.Column("damage_dealt", sa.Integer(), nullable=False),
        sa.Column("kills", sa.Integer(), nullable=False),
        sa.Column("survived", sa.Boolean(), nullable=False),
        sa.Column("spots", sa.Integer(), nullable=False),
        sa.Column("result", sa.String(length=32), nullable=True),
        *timestamp_columns(),
        sa.ForeignKeyConstraint(["battle_id"], ["battles.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["player_id"], ["players.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("battle_id", "player_id", name="uq_battle_player"),
    )
    op.create_index(
        op.f("ix_battle_participants_player_id"),
        "battle_participants",
        ["player_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_battle_participants_player_id"), table_name="battle_participants")
    op.drop_table("battle_participants")
    op.drop_index(op.f("ix_performance_scores_team_id"), table_name="performance_scores")
    op.drop_index(op.f("ix_performance_scores_player_id"), table_name="performance_scores")
    op.drop_table("performance_scores")
    op.drop_table("battles")
    op.drop_table("team_players")
    op.drop_index(op.f("ix_scrim_sessions_team_id"), table_name="scrim_sessions")
    op.drop_table("scrim_sessions")
    op.drop_index(op.f("ix_replay_uploads_team_id"), table_name="replay_uploads")
    op.drop_index(op.f("ix_replay_uploads_status"), table_name="replay_uploads")
    op.drop_table("replay_uploads")
    op.drop_table("teams")
    op.drop_index(op.f("ix_players_wargaming_account_id"), table_name="players")
    op.drop_index(op.f("ix_players_nickname"), table_name="players")
    op.drop_table("players")
