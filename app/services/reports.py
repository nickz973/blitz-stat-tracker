from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Player
from app.scoring.calculator import PlayerPerformanceScore, calculate_player_performance_score
from app.services.players import PlayerStats, get_player_stats
from app.services.teams import TeamStats, get_team_stats


@dataclass(frozen=True)
class PlayerReport:
    stats: PlayerStats
    performance_score: PlayerPerformanceScore | None


@dataclass(frozen=True)
class PlayerComparison:
    player_a: PlayerReport
    player_b: PlayerReport


@dataclass(frozen=True)
class TeamReport:
    team_stats: TeamStats
    leaderboard: list[PlayerReport]


def get_player_report(
    *,
    db: Session,
    team_id: str,
    player_id: str,
    date_range_start: datetime | None = None,
    date_range_end: datetime | None = None,
    scrim_session_id: str | None = None,
    minimum_battles: int = 1,
) -> PlayerReport | None:
    stats = get_player_stats(
        db=db,
        team_id=team_id,
        player_id=player_id,
        date_range_start=date_range_start,
        date_range_end=date_range_end,
        scrim_session_id=scrim_session_id,
        minimum_battles=minimum_battles,
    )
    if stats is None:
        return None

    performance_score = calculate_player_performance_score(
        db=db,
        team_id=team_id,
        player_id=player_id,
        date_range_start=date_range_start,
        date_range_end=date_range_end,
        scrim_session_id=scrim_session_id,
        minimum_battles=minimum_battles,
    )
    return PlayerReport(stats=stats, performance_score=performance_score)


def get_leaderboard(
    *,
    db: Session,
    team_id: str,
    date_range_start: datetime | None = None,
    date_range_end: datetime | None = None,
    scrim_session_id: str | None = None,
    minimum_battles: int = 1,
) -> list[PlayerReport]:
    team_stats = get_team_stats(
        db=db,
        team_id=team_id,
        date_range_start=date_range_start,
        date_range_end=date_range_end,
        scrim_session_id=scrim_session_id,
        minimum_battles=minimum_battles,
    )
    if team_stats is None:
        return []

    reports = [
        report
        for player_stats in team_stats.player_stats
        if (
            report := get_player_report(
                db=db,
                team_id=team_id,
                player_id=player_stats.player_id,
                date_range_start=date_range_start,
                date_range_end=date_range_end,
                scrim_session_id=scrim_session_id,
                minimum_battles=minimum_battles,
            )
        )
        is not None
    ]

    return sorted(
        reports,
        key=lambda report: (
            report.performance_score.score if report.performance_score else 0.0,
            report.stats.average_damage,
        ),
        reverse=True,
    )


def compare_players(
    *,
    db: Session,
    team_id: str,
    player_a_id: str,
    player_b_id: str,
    date_range_start: datetime | None = None,
    date_range_end: datetime | None = None,
    scrim_session_id: str | None = None,
    minimum_battles: int = 1,
) -> PlayerComparison | None:
    player_a = get_player_report(
        db=db,
        team_id=team_id,
        player_id=player_a_id,
        date_range_start=date_range_start,
        date_range_end=date_range_end,
        scrim_session_id=scrim_session_id,
        minimum_battles=minimum_battles,
    )
    player_b = get_player_report(
        db=db,
        team_id=team_id,
        player_id=player_b_id,
        date_range_start=date_range_start,
        date_range_end=date_range_end,
        scrim_session_id=scrim_session_id,
        minimum_battles=minimum_battles,
    )
    if player_a is None or player_b is None:
        return None
    return PlayerComparison(player_a=player_a, player_b=player_b)


def get_latest_team_report(
    *,
    db: Session,
    team_id: str,
    scrim_session_id: str | None = None,
    minimum_battles: int = 1,
) -> TeamReport | None:
    team_stats = get_team_stats(
        db=db,
        team_id=team_id,
        scrim_session_id=scrim_session_id,
        minimum_battles=minimum_battles,
    )
    if team_stats is None:
        return None

    return TeamReport(
        team_stats=team_stats,
        leaderboard=get_leaderboard(
            db=db,
            team_id=team_id,
            scrim_session_id=scrim_session_id,
            minimum_battles=minimum_battles,
        ),
    )


def find_player_by_nickname(db: Session, nickname: str) -> Player | None:
    return db.scalar(select(Player).where(Player.nickname == nickname))
