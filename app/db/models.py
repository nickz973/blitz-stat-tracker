from __future__ import annotations

from datetime import datetime
from uuid import uuid4

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
from sqlalchemy.sql import func


def new_uuid() -> str:
    return str(uuid4())


class Base(DeclarativeBase):
    pass


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


class Team(TimestampMixin, Base):
    __tablename__ = "teams"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    discord_guild_id: Mapped[str | None] = mapped_column(String(32), unique=True)

    players: Mapped[list[TeamPlayer]] = relationship(
        back_populates="team",
        cascade="all, delete-orphan",
    )
    replay_uploads: Mapped[list[ReplayUpload]] = relationship(back_populates="team")
    scrim_sessions: Mapped[list[ScrimSession]] = relationship(back_populates="team")
    performance_scores: Mapped[list[PerformanceScore]] = relationship(back_populates="team")


class Player(TimestampMixin, Base):
    __tablename__ = "players"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    nickname: Mapped[str] = mapped_column(String(120), nullable=False, unique=True, index=True)
    wargaming_account_id: Mapped[str | None] = mapped_column(String(32), unique=True, index=True)

    teams: Mapped[list[TeamPlayer]] = relationship(
        back_populates="player",
        cascade="all, delete-orphan",
    )
    battle_participants: Mapped[list[BattleParticipant]] = relationship(back_populates="player")
    performance_scores: Mapped[list[PerformanceScore]] = relationship(back_populates="player")


class TeamPlayer(TimestampMixin, Base):
    __tablename__ = "team_players"
    __table_args__ = (UniqueConstraint("team_id", "player_id", name="uq_team_players_team_player"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    team_id: Mapped[str] = mapped_column(ForeignKey("teams.id", ondelete="CASCADE"), nullable=False)
    player_id: Mapped[str] = mapped_column(
        ForeignKey("players.id", ondelete="CASCADE"),
        nullable=False,
    )
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    joined_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    team: Mapped[Team] = relationship(back_populates="players")
    player: Mapped[Player] = relationship(back_populates="teams")


class ReplayUpload(TimestampMixin, Base):
    __tablename__ = "replay_uploads"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    team_id: Mapped[str] = mapped_column(ForeignKey("teams.id"), nullable=False, index=True)
    scrim_session_id: Mapped[str | None] = mapped_column(ForeignKey("scrim_sessions.id"))
    uploaded_by_discord_id: Mapped[str | None] = mapped_column(String(32))
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    storage_path: Mapped[str] = mapped_column(String(500), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False, index=True)
    error_message: Mapped[str | None] = mapped_column(Text)
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    team: Mapped[Team] = relationship(back_populates="replay_uploads")
    scrim_session: Mapped[ScrimSession | None] = relationship()
    battles: Mapped[list[Battle]] = relationship(back_populates="replay_upload")


class ScrimSession(TimestampMixin, Base):
    __tablename__ = "scrim_sessions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    team_id: Mapped[str] = mapped_column(ForeignKey("teams.id"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    team: Mapped[Team] = relationship(back_populates="scrim_sessions")
    battles: Mapped[list[Battle]] = relationship(back_populates="scrim_session")


class Battle(TimestampMixin, Base):
    __tablename__ = "battles"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    replay_upload_id: Mapped[str] = mapped_column(ForeignKey("replay_uploads.id"), nullable=False)
    scrim_session_id: Mapped[str | None] = mapped_column(ForeignKey("scrim_sessions.id"))
    map_name: Mapped[str | None] = mapped_column(String(120))
    battle_started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    result: Mapped[str | None] = mapped_column(String(32))
    tier: Mapped[int | None] = mapped_column(Integer)
    game_mode: Mapped[str | None] = mapped_column(String(80))
    parser_name: Mapped[str | None] = mapped_column(String(80))
    parser_version: Mapped[str | None] = mapped_column(String(80))

    replay_upload: Mapped[ReplayUpload] = relationship(back_populates="battles")
    scrim_session: Mapped[ScrimSession | None] = relationship(back_populates="battles")
    participants: Mapped[list[BattleParticipant]] = relationship(
        back_populates="battle",
        cascade="all, delete-orphan",
    )


class BattleParticipant(TimestampMixin, Base):
    __tablename__ = "battle_participants"
    __table_args__ = (UniqueConstraint("battle_id", "player_id", name="uq_battle_player"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    battle_id: Mapped[str] = mapped_column(
        ForeignKey("battles.id", ondelete="CASCADE"),
        nullable=False,
    )
    player_id: Mapped[str] = mapped_column(ForeignKey("players.id"), nullable=False, index=True)
    team_side: Mapped[str | None] = mapped_column(String(32))
    tank_name: Mapped[str | None] = mapped_column(String(120))
    tank_id: Mapped[str | None] = mapped_column(String(32))
    tank_class: Mapped[str | None] = mapped_column(String(32))
    damage_dealt: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    kills: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    survived: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    survival_known: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    spots: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    spots_known: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    result: Mapped[str | None] = mapped_column(String(32))

    battle: Mapped[Battle] = relationship(back_populates="participants")
    player: Mapped[Player] = relationship(back_populates="battle_participants")


class PerformanceScore(TimestampMixin, Base):
    __tablename__ = "performance_scores"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    team_id: Mapped[str] = mapped_column(ForeignKey("teams.id"), nullable=False, index=True)
    player_id: Mapped[str] = mapped_column(ForeignKey("players.id"), nullable=False, index=True)
    score: Mapped[float] = mapped_column(Float, nullable=False)
    damage_index: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    survival_index: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    spotting_index: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    win_index: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    consistency_index: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    kill_index: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    battles_counted: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    date_range_start: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    date_range_end: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    team: Mapped[Team] = relationship(back_populates="performance_scores")
    player: Mapped[Player] = relationship(back_populates="performance_scores")
