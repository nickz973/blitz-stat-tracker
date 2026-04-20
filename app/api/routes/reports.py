import logging
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.dependencies import get_db
from app.db.models import Player, Team
from app.scoring.calculator import PlayerPerformanceScore
from app.services.players import PlayerStats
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
from app.services.teams import TeamStats
from app.services.wargaming import WargamingAPIError, create_wargaming_client

router = APIRouter(prefix="/teams/{team_id}", tags=["reports"])
logger = logging.getLogger(__name__)


class PlayerStatsResponse(BaseModel):
    player_id: str
    nickname: str
    battles_played: int
    average_damage: float
    average_kills: float
    survival_rate: float
    survival_entries: int
    average_spots: float
    spot_entries: int
    win_rate: float
    most_used_tanks: list[tuple[str, int]]
    meets_minimum_battles: bool


class PerformanceScoreResponse(BaseModel):
    team_id: str
    player_id: str
    score: float
    damage_index: float
    survival_index: float
    spotting_index: float
    win_index: float
    consistency_index: float
    kill_index: float
    battles_counted: int
    meets_minimum_battles: bool
    date_range_start: datetime | None
    date_range_end: datetime | None


class PublicPlayerStatsResponse(BaseModel):
    account_id: str
    nickname: str | None
    total_battles: int
    win_rate: float
    average_damage: float
    unavailable_reason: str | None = None


class PlayerReportResponse(BaseModel):
    stats: PlayerStatsResponse
    performance_score: PerformanceScoreResponse | None
    public_stats: PublicPlayerStatsResponse | None = None


class TeamStatsResponse(BaseModel):
    team_id: str
    team_name: str
    battles_played: int
    participant_entries: int
    average_damage: float
    survival_rate: float
    survival_entries: int
    win_rate: float
    average_spots: float
    spot_entries: int
    player_stats: list[PlayerStatsResponse]
    meets_minimum_battles: bool


class TeamReportResponse(BaseModel):
    team_stats: TeamStatsResponse
    leaderboard: list[PlayerReportResponse]


class PlayerComparisonResponse(BaseModel):
    player_a: PlayerReportResponse
    player_b: PlayerReportResponse


def date_query(value: str | None) -> datetime | None:
    if value is None:
        return None
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def require_team(db: Session, team_id: str) -> None:
    if db.get(Team, team_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Team was not found.")


def resolve_player(db: Session, value: str) -> Player | None:
    return find_player_by_nickname(db, value) or db.get(Player, value)


def stats_response(stats: PlayerStats) -> PlayerStatsResponse:
    return PlayerStatsResponse(
        player_id=stats.player_id,
        nickname=stats.nickname,
        battles_played=stats.battles_played,
        average_damage=stats.average_damage,
        average_kills=stats.average_kills,
        survival_rate=stats.survival_rate,
        survival_entries=stats.survival_entries,
        average_spots=stats.average_spots,
        spot_entries=stats.spot_entries,
        win_rate=stats.win_rate,
        most_used_tanks=stats.most_used_tanks,
        meets_minimum_battles=stats.meets_minimum_battles,
    )


def score_response(score: PlayerPerformanceScore | None) -> PerformanceScoreResponse | None:
    if score is None:
        return None
    return PerformanceScoreResponse(
        team_id=score.team_id,
        player_id=score.player_id,
        score=score.score,
        damage_index=score.damage_index,
        survival_index=score.survival_index,
        spotting_index=score.spotting_index,
        win_index=score.win_index,
        consistency_index=score.consistency_index,
        kill_index=score.kill_index,
        battles_counted=score.battles_counted,
        meets_minimum_battles=score.meets_minimum_battles,
        date_range_start=score.date_range_start,
        date_range_end=score.date_range_end,
    )


def player_report_response(
    report: PlayerReport,
    public_stats: PublicPlayerStatsResponse | None = None,
) -> PlayerReportResponse:
    return PlayerReportResponse(
        stats=stats_response(report.stats),
        performance_score=score_response(report.performance_score),
        public_stats=public_stats,
    )


def optional_public_stats(db: Session, player_id: str) -> PublicPlayerStatsResponse | None:
    player = db.get(Player, player_id)
    if player is None or player.wargaming_account_id is None:
        return None

    try:
        summary = create_wargaming_client().public_account_summary(player.wargaming_account_id)
    except WargamingAPIError as error:
        return PublicPlayerStatsResponse(
            account_id=player.wargaming_account_id,
            nickname=player.nickname,
            total_battles=0,
            win_rate=0.0,
            average_damage=0.0,
            unavailable_reason=str(error),
        )

    return PublicPlayerStatsResponse(
        account_id=summary["account_id"],
        nickname=summary["nickname"],
        total_battles=summary["total_battles"],
        win_rate=summary["win_rate"],
        average_damage=summary["average_damage"],
    )


def team_stats_response(stats: TeamStats) -> TeamStatsResponse:
    return TeamStatsResponse(
        team_id=stats.team_id,
        team_name=stats.team_name,
        battles_played=stats.battles_played,
        participant_entries=stats.participant_entries,
        average_damage=stats.average_damage,
        survival_rate=stats.survival_rate,
        survival_entries=stats.survival_entries,
        win_rate=stats.win_rate,
        average_spots=stats.average_spots,
        spot_entries=stats.spot_entries,
        player_stats=[stats_response(player_stats) for player_stats in stats.player_stats],
        meets_minimum_battles=stats.meets_minimum_battles,
    )


def team_report_response(report: TeamReport) -> TeamReportResponse:
    return TeamReportResponse(
        team_stats=team_stats_response(report.team_stats),
        leaderboard=[player_report_response(player_report) for player_report in report.leaderboard],
    )


def comparison_response(comparison: PlayerComparison) -> PlayerComparisonResponse:
    return PlayerComparisonResponse(
        player_a=player_report_response(comparison.player_a),
        player_b=player_report_response(comparison.player_b),
    )


@router.get("/players/{player_id}/stats", response_model=PlayerReportResponse)
def player_stats(
    team_id: str,
    player_id: str,
    db: Annotated[Session, Depends(get_db)],
    date_from: Annotated[str | None, Query()] = None,
    date_to: Annotated[str | None, Query()] = None,
    minimum_battles: Annotated[int, Query(ge=1)] = 1,
    include_public: Annotated[bool, Query()] = False,
) -> PlayerReportResponse:
    require_team(db, team_id)
    report = get_player_report(
        db=db,
        team_id=team_id,
        player_id=player_id,
        date_range_start=date_query(date_from),
        date_range_end=date_query(date_to),
        minimum_battles=minimum_battles,
    )
    if report is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Player was not found.")
    public_stats = optional_public_stats(db, report.stats.player_id) if include_public else None
    logger.info(
        "Player report generated",
        extra={"team_id": team_id, "player_id": report.stats.player_id},
    )
    return player_report_response(report, public_stats=public_stats)


@router.get("/leaderboard", response_model=list[PlayerReportResponse])
def leaderboard(
    team_id: str,
    db: Annotated[Session, Depends(get_db)],
    date_from: Annotated[str | None, Query()] = None,
    date_to: Annotated[str | None, Query()] = None,
    minimum_battles: Annotated[int, Query(ge=1)] = 1,
) -> list[PlayerReportResponse]:
    require_team(db, team_id)
    reports = get_leaderboard(
        db=db,
        team_id=team_id,
        date_range_start=date_query(date_from),
        date_range_end=date_query(date_to),
        minimum_battles=minimum_battles,
    )
    logger.info("Leaderboard generated", extra={"team_id": team_id, "players": len(reports)})
    return [player_report_response(report) for report in reports]


@router.get("/compare", response_model=PlayerComparisonResponse)
def compare(
    team_id: str,
    db: Annotated[Session, Depends(get_db)],
    player_a: Annotated[str, Query()],
    player_b: Annotated[str, Query()],
    date_from: Annotated[str | None, Query()] = None,
    date_to: Annotated[str | None, Query()] = None,
    minimum_battles: Annotated[int, Query(ge=1)] = 1,
) -> PlayerComparisonResponse:
    require_team(db, team_id)
    player_a_record = resolve_player(db, player_a)
    player_b_record = resolve_player(db, player_b)
    if player_a_record is None or player_b_record is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Player was not found.")

    comparison = compare_players(
        db=db,
        team_id=team_id,
        player_a_id=player_a_record.id,
        player_b_id=player_b_record.id,
        date_range_start=date_query(date_from),
        date_range_end=date_query(date_to),
        minimum_battles=minimum_battles,
    )
    if comparison is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Player was not found.")
    logger.info(
        "Player comparison generated",
        extra={
            "team_id": team_id,
            "player_a": player_a_record.id,
            "player_b": player_b_record.id,
        },
    )
    return comparison_response(comparison)


@router.get("/reports/latest", response_model=TeamReportResponse)
def latest_report(
    team_id: str,
    db: Annotated[Session, Depends(get_db)],
    minimum_battles: Annotated[int, Query(ge=1)] = 1,
) -> TeamReportResponse:
    require_team(db, team_id)
    report = get_latest_team_report(db=db, team_id=team_id, minimum_battles=minimum_battles)
    if report is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Team was not found.")
    logger.info("Latest team report generated", extra={"team_id": team_id})
    return team_report_response(report)
