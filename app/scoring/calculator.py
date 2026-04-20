from dataclasses import dataclass
from datetime import datetime
from statistics import pstdev

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Battle, BattleParticipant, PerformanceScore, ReplayUpload
from app.scoring.baselines import clamp, safe_index
from app.services.players import apply_battle_filters, get_player_stats
from app.services.teams import get_team_stats

DAMAGE_WEIGHT = 0.35
SURVIVAL_WEIGHT = 0.20
SPOTTING_WEIGHT = 0.15
WIN_WEIGHT = 0.15
CONSISTENCY_WEIGHT = 0.10
KILL_WEIGHT = 0.05
AVERAGE_INDEX_SCORE = 75.0


@dataclass(frozen=True)
class PlayerPerformanceScore:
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
    date_range_start: datetime | None = None
    date_range_end: datetime | None = None


def calculate_player_performance_score(
    *,
    db: Session,
    team_id: str,
    player_id: str,
    date_range_start: datetime | None = None,
    date_range_end: datetime | None = None,
    scrim_session_id: str | None = None,
    minimum_battles: int = 1,
) -> PlayerPerformanceScore | None:
    player_stats = get_player_stats(
        db=db,
        team_id=team_id,
        player_id=player_id,
        date_range_start=date_range_start,
        date_range_end=date_range_end,
        scrim_session_id=scrim_session_id,
        minimum_battles=minimum_battles,
    )
    team_stats = get_team_stats(
        db=db,
        team_id=team_id,
        date_range_start=date_range_start,
        date_range_end=date_range_end,
        scrim_session_id=scrim_session_id,
        minimum_battles=minimum_battles,
    )
    if player_stats is None or team_stats is None:
        return None

    player_damages = get_player_damage_values(
        db=db,
        team_id=team_id,
        player_id=player_id,
        date_range_start=date_range_start,
        date_range_end=date_range_end,
        scrim_session_id=scrim_session_id,
    )

    damage_index = safe_index(player_stats.average_damage, team_stats.average_damage)
    survival_available = bool(player_stats.survival_entries and team_stats.survival_entries)
    spotting_available = bool(player_stats.spot_entries and team_stats.spot_entries)
    survival_index = (
        safe_index(player_stats.survival_rate, team_stats.survival_rate)
        if survival_available
        else 0.0
    )
    spotting_index = (
        safe_index(player_stats.average_spots, team_stats.average_spots)
        if spotting_available
        else 0.0
    )
    win_index = safe_index(player_stats.win_rate, team_stats.win_rate)
    consistency_index = calculate_consistency_index(player_damages)
    kill_index = safe_index(player_stats.average_kills, team_average_kills(team_stats.player_stats))

    raw_score = weighted_average_score(
        [
            (DAMAGE_WEIGHT, index_to_score(damage_index), True),
            (SURVIVAL_WEIGHT, index_to_score(survival_index), survival_available),
            (SPOTTING_WEIGHT, index_to_score(spotting_index), spotting_available),
            (WIN_WEIGHT, index_to_score(win_index), True),
            (CONSISTENCY_WEIGHT, consistency_index * 100, True),
            (KILL_WEIGHT, index_to_score(kill_index), True),
        ]
    )

    return PlayerPerformanceScore(
        team_id=team_id,
        player_id=player_id,
        score=round(clamp(raw_score, maximum=100.0), 2),
        damage_index=round(damage_index, 4),
        survival_index=round(survival_index, 4),
        spotting_index=round(spotting_index, 4),
        win_index=round(win_index, 4),
        consistency_index=round(consistency_index, 4),
        kill_index=round(kill_index, 4),
        battles_counted=player_stats.battles_played,
        meets_minimum_battles=player_stats.meets_minimum_battles,
        date_range_start=date_range_start,
        date_range_end=date_range_end,
    )


def store_performance_score(
    *,
    db: Session,
    performance_score: PlayerPerformanceScore,
) -> PerformanceScore:
    snapshot = PerformanceScore(
        team_id=performance_score.team_id,
        player_id=performance_score.player_id,
        score=performance_score.score,
        damage_index=performance_score.damage_index,
        survival_index=performance_score.survival_index,
        spotting_index=performance_score.spotting_index,
        win_index=performance_score.win_index,
        consistency_index=performance_score.consistency_index,
        kill_index=performance_score.kill_index,
        battles_counted=performance_score.battles_counted,
        date_range_start=performance_score.date_range_start,
        date_range_end=performance_score.date_range_end,
    )
    db.add(snapshot)
    db.commit()
    db.refresh(snapshot)
    return snapshot


def calculate_and_store_performance_score(
    *,
    db: Session,
    team_id: str,
    player_id: str,
    date_range_start: datetime | None = None,
    date_range_end: datetime | None = None,
    scrim_session_id: str | None = None,
    minimum_battles: int = 1,
) -> PerformanceScore | None:
    performance_score = calculate_player_performance_score(
        db=db,
        team_id=team_id,
        player_id=player_id,
        date_range_start=date_range_start,
        date_range_end=date_range_end,
        scrim_session_id=scrim_session_id,
        minimum_battles=minimum_battles,
    )
    if performance_score is None:
        return None
    return store_performance_score(db=db, performance_score=performance_score)


def get_player_damage_values(
    *,
    db: Session,
    team_id: str,
    player_id: str,
    date_range_start: datetime | None = None,
    date_range_end: datetime | None = None,
    scrim_session_id: str | None = None,
) -> list[int]:
    participants = db.scalars(
        apply_battle_filters(
            select(BattleParticipant)
            .join(Battle)
            .join(ReplayUpload)
            .where(ReplayUpload.team_id == team_id)
            .where(BattleParticipant.player_id == player_id),
            date_range_start=date_range_start,
            date_range_end=date_range_end,
            scrim_session_id=scrim_session_id,
        )
    ).all()
    return [participant.damage_dealt for participant in participants]


def calculate_consistency_index(damage_values: list[int]) -> float:
    if not damage_values:
        return 0.0
    if len(damage_values) == 1:
        return 1.0

    average_damage = sum(damage_values) / len(damage_values)
    if average_damage <= 0:
        return 0.0

    coefficient_of_variation = pstdev(damage_values) / average_damage
    return round(clamp(1 - coefficient_of_variation, maximum=1.0), 4)


def index_to_score(index: float) -> float:
    if index <= 1.0:
        return clamp(index, maximum=1.0) * AVERAGE_INDEX_SCORE
    return AVERAGE_INDEX_SCORE + (clamp(index) - 1.0) * (100.0 - AVERAGE_INDEX_SCORE)


def weighted_average_score(metrics: list[tuple[float, float, bool]]) -> float:
    available_metrics = [
        (weight, score) for weight, score, available in metrics if available
    ]
    total_weight = sum(weight for weight, _score in available_metrics)
    if total_weight <= 0:
        return 0.0
    return sum(weight * score for weight, score in available_metrics) / total_weight


def team_average_kills(player_stats) -> float:
    player_stats = list(player_stats)
    if not player_stats:
        return 0.0
    return sum(stats.average_kills for stats in player_stats) / len(player_stats)
