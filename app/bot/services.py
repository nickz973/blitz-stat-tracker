from dataclasses import dataclass
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.models import Player, Team
from app.services.reports import (
    PlayerComparison,
    PlayerReport,
    TeamReport,
    compare_players,
    find_player_by_nickname,
    get_latest_team_report,
    get_leaderboard,
    get_player_report,
)
from app.services.scrim_sessions import (
    ScrimSessionError,
    get_or_create_scrim_session,
    get_scrim_session_by_name,
    list_scrim_session_names,
)
from app.services.uploads import (
    create_replay_upload_record,
    extract_replays_from_zip,
    store_replay_bytes,
)
from app.workers.queue import enqueue_replay_processing
from app.workers.replay_jobs import process_replay_upload_with_session


class BotServiceError(RuntimeError):
    pass


@dataclass(frozen=True)
class ReplayUploadResult:
    filename: str
    upload_id: str
    job_id: str


def get_team_for_discord_guild(db: Session, discord_guild_id: int | str | None) -> Team:
    if discord_guild_id is None:
        raise BotServiceError("Use this command inside a linked team server.")

    team = db.scalar(select(Team).where(Team.discord_guild_id == str(discord_guild_id)))
    if team is None:
        raise BotServiceError("This Discord server is not linked to a team yet.")
    return team


def register_team_for_guild(
    *,
    db: Session,
    discord_guild_id: int | str | None,
    team_name: str,
) -> Team:
    if discord_guild_id is None:
        raise BotServiceError("Use this command inside the Discord server you want to link.")

    normalized_name = team_name.strip()
    if not normalized_name:
        raise BotServiceError("Team name cannot be empty.")

    guild_id = str(discord_guild_id)
    team = db.scalar(select(Team).where(Team.discord_guild_id == guild_id))
    if team is not None:
        team.name = normalized_name
        db.commit()
        db.refresh(team)
        return team

    team = db.scalar(
        select(Team).where(Team.name == normalized_name, Team.discord_guild_id.is_(None))
    )
    if team is None:
        team = Team(name=normalized_name, discord_guild_id=guild_id)
        db.add(team)
    else:
        team.discord_guild_id = guild_id

    db.commit()
    db.refresh(team)
    return team


def resolve_player(db: Session, value: str) -> Player:
    player = find_player_by_nickname(db, value) or db.get(Player, value)
    if player is None:
        raise BotServiceError(f"Player was not found: {value}")
    return player


def upload_scrim_replay_batch(
    *,
    db: Session,
    discord_guild_id: int | str | None,
    uploaded_by_discord_id: int | str | None,
    filename: str,
    content: bytes,
    scrim_name: str | None = None,
) -> list[ReplayUploadResult]:
    if not filename.lower().endswith(".zip"):
        raise BotServiceError("Batch uploads must be a .zip file containing .wotbreplay files.")

    team = get_team_for_discord_guild(db, discord_guild_id)
    settings = get_settings()
    scrim_session_id = get_upload_scrim_session_id(db=db, team_id=team.id, scrim_name=scrim_name)
    replays = extract_replays_from_zip(
        content=content,
        max_replay_count=settings.max_batch_replay_upload_count,
        max_replay_bytes=settings.max_replay_upload_bytes,
    )
    return [
        create_and_process_upload(
            db=db,
            team=team,
            uploaded_by_discord_id=uploaded_by_discord_id,
            filename=replay_filename,
            content=replay_content,
            scrim_session_id=scrim_session_id,
        )
        for replay_filename, replay_content in replays
    ]


def create_and_process_upload(
    *,
    db: Session,
    team: Team,
    uploaded_by_discord_id: int | str | None,
    filename: str,
    content: bytes,
    scrim_session_id: str | None = None,
) -> ReplayUploadResult:
    settings = get_settings()
    upload_id = str(uuid4())
    storage_path, _bytes_stored = store_replay_bytes(
        content=content,
        original_filename=filename,
        storage_root=settings.replay_storage_path,
        team_id=team.id,
        upload_id=upload_id,
        max_bytes=settings.max_replay_upload_bytes,
    )
    replay_upload = create_replay_upload_record(
        db=db,
        upload_id=upload_id,
        team_id=team.id,
        scrim_session_id=scrim_session_id,
        uploaded_by_discord_id=str(uploaded_by_discord_id) if uploaded_by_discord_id else None,
        original_filename=filename,
        storage_path=storage_path,
    )
    if settings.replay_processing_mode.strip().lower() == "inline":
        battle_id = process_replay_upload_with_session(
            db=db,
            replay_upload_id=replay_upload.id,
            scrim_session_id=scrim_session_id,
        )
        return ReplayUploadResult(
            filename=filename,
            upload_id=replay_upload.id,
            job_id=f"processed-inline:{battle_id}",
        )

    job_id = enqueue_replay_processing(replay_upload.id)
    return ReplayUploadResult(filename=filename, upload_id=replay_upload.id, job_id=job_id)


def player_report_for_guild(
    *,
    db: Session,
    discord_guild_id: int | str | None,
    player: str,
    scrim_name: str | None = None,
    minimum_battles: int = 1,
) -> PlayerReport:
    team = get_team_for_discord_guild(db, discord_guild_id)
    player_record = resolve_player(db, player)
    scrim_session_id = get_report_scrim_session_id(db=db, team_id=team.id, scrim_name=scrim_name)
    report = get_player_report(
        db=db,
        team_id=team.id,
        player_id=player_record.id,
        scrim_session_id=scrim_session_id,
        minimum_battles=minimum_battles,
    )
    if report is None:
        raise BotServiceError(f"No scrim stats found for player: {player}")
    return report


def leaderboard_for_guild(
    *,
    db: Session,
    discord_guild_id: int | str | None,
    scrim_name: str | None = None,
    minimum_battles: int = 1,
) -> list[PlayerReport]:
    team = get_team_for_discord_guild(db, discord_guild_id)
    scrim_session_id = get_report_scrim_session_id(db=db, team_id=team.id, scrim_name=scrim_name)
    return get_leaderboard(
        db=db,
        team_id=team.id,
        scrim_session_id=scrim_session_id,
        minimum_battles=minimum_battles,
    )


def team_report_for_guild(
    *,
    db: Session,
    discord_guild_id: int | str | None,
    scrim_name: str | None = None,
    minimum_battles: int = 1,
) -> TeamReport:
    team = get_team_for_discord_guild(db, discord_guild_id)
    scrim_session_id = get_report_scrim_session_id(db=db, team_id=team.id, scrim_name=scrim_name)
    report = get_latest_team_report(
        db=db,
        team_id=team.id,
        scrim_session_id=scrim_session_id,
        minimum_battles=minimum_battles,
    )
    if report is None:
        raise BotServiceError("No scrim report is available yet.")
    return report


def compare_players_for_guild(
    *,
    db: Session,
    discord_guild_id: int | str | None,
    player_a: str,
    player_b: str,
    scrim_name: str | None = None,
    minimum_battles: int = 1,
) -> PlayerComparison:
    team = get_team_for_discord_guild(db, discord_guild_id)
    player_a_record = resolve_player(db, player_a)
    player_b_record = resolve_player(db, player_b)
    scrim_session_id = get_report_scrim_session_id(db=db, team_id=team.id, scrim_name=scrim_name)
    comparison = compare_players(
        db=db,
        team_id=team.id,
        player_a_id=player_a_record.id,
        player_b_id=player_b_record.id,
        scrim_session_id=scrim_session_id,
        minimum_battles=minimum_battles,
    )
    if comparison is None:
        raise BotServiceError("Could not compare those players.")
    return comparison


def get_upload_scrim_session_id(
    *,
    db: Session,
    team_id: str,
    scrim_name: str | None,
) -> str | None:
    if scrim_name is None:
        return None
    try:
        return get_or_create_scrim_session(db=db, team_id=team_id, name=scrim_name).id
    except ScrimSessionError as exc:
        raise BotServiceError(str(exc)) from exc


def get_report_scrim_session_id(
    *,
    db: Session,
    team_id: str,
    scrim_name: str | None,
) -> str | None:
    if scrim_name is None:
        return None
    try:
        session = get_scrim_session_by_name(db=db, team_id=team_id, name=scrim_name)
    except ScrimSessionError as exc:
        raise BotServiceError(str(exc)) from exc
    if session is None:
        raise BotServiceError(f"Scrim was not found: {scrim_name}")
    return session.id


def scrim_name_choices_for_guild(
    *,
    db: Session,
    discord_guild_id: int | str | None,
    search: str = "",
) -> list[str]:
    team = get_team_for_discord_guild(db, discord_guild_id)
    return list_scrim_session_names(db=db, team_id=team.id, search=search)
