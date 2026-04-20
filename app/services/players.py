from dataclasses import dataclass, field
from datetime import datetime

from sqlalchemy import Select, select
from sqlalchemy.orm import Session

from app.db.models import Battle, BattleParticipant, Player, ReplayUpload


@dataclass(frozen=True)
class PlayerStats:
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
    most_used_tanks: list[tuple[str, int]] = field(default_factory=list)
    meets_minimum_battles: bool = True


def get_player_stats(
    *,
    db: Session,
    team_id: str,
    player_id: str,
    date_range_start: datetime | None = None,
    date_range_end: datetime | None = None,
    scrim_session_id: str | None = None,
    minimum_battles: int = 1,
) -> PlayerStats | None:
    player = db.get(Player, player_id)
    if player is None:
        return None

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

    return build_player_stats(
        player=player,
        participants=list(participants),
        minimum_battles=minimum_battles,
    )


def build_player_stats(
    *,
    player: Player,
    participants: list[BattleParticipant],
    minimum_battles: int = 1,
) -> PlayerStats:
    battles_played = len(participants)
    if battles_played == 0:
        return PlayerStats(
            player_id=player.id,
            nickname=player.nickname,
            battles_played=0,
            average_damage=0.0,
            average_kills=0.0,
            survival_rate=0.0,
            survival_entries=0,
            average_spots=0.0,
            spot_entries=0,
            win_rate=0.0,
            most_used_tanks=[],
            meets_minimum_battles=False,
        )

    tank_counts: dict[str, int] = {}
    for participant in participants:
        tank_name = participant.tank_name or participant.tank_id or "Unknown"
        tank_counts[tank_name] = tank_counts.get(tank_name, 0) + 1

    most_used_tanks = sorted(tank_counts.items(), key=lambda item: (-item[1], item[0]))
    survival_participants = [
        participant for participant in participants if participant.survival_known
    ]
    spot_participants = [
        participant for participant in participants if participant.spots_known
    ]

    return PlayerStats(
        player_id=player.id,
        nickname=player.nickname,
        battles_played=battles_played,
        average_damage=average(participant.damage_dealt for participant in participants),
        average_kills=average(participant.kills for participant in participants),
        survival_rate=rate(participant.survived for participant in survival_participants),
        survival_entries=len(survival_participants),
        average_spots=average(participant.spots for participant in spot_participants),
        spot_entries=len(spot_participants),
        win_rate=rate(participant.result == "win" for participant in participants),
        most_used_tanks=most_used_tanks,
        meets_minimum_battles=battles_played >= minimum_battles,
    )


def apply_battle_filters(
    query: Select[tuple[BattleParticipant]],
    *,
    date_range_start: datetime | None = None,
    date_range_end: datetime | None = None,
    scrim_session_id: str | None = None,
) -> Select[tuple[BattleParticipant]]:
    if scrim_session_id is not None:
        query = query.where(Battle.scrim_session_id == scrim_session_id)
    if date_range_start is not None:
        query = query.where(Battle.battle_started_at >= date_range_start)
    if date_range_end is not None:
        query = query.where(Battle.battle_started_at <= date_range_end)
    return query


def average(values) -> float:
    values = list(values)
    if not values:
        return 0.0
    return sum(values) / len(values)


def rate(values) -> float:
    values = list(values)
    if not values:
        return 0.0
    return sum(1 for value in values if value) / len(values)
