from dataclasses import dataclass, field
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Battle, BattleParticipant, Player, ReplayUpload, Team
from app.services.players import PlayerStats, build_player_stats, rate


@dataclass(frozen=True)
class TeamStats:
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
    player_stats: list[PlayerStats] = field(default_factory=list)
    meets_minimum_battles: bool = True


def get_team_stats(
    *,
    db: Session,
    team_id: str,
    date_range_start: datetime | None = None,
    date_range_end: datetime | None = None,
    scrim_session_id: str | None = None,
    minimum_battles: int = 1,
) -> TeamStats | None:
    team = db.get(Team, team_id)
    if team is None:
        return None

    battles = db.scalars(
        apply_team_battle_filters(
            select(Battle)
            .join(ReplayUpload)
            .where(ReplayUpload.team_id == team_id)
            .order_by(Battle.battle_started_at),
            date_range_start=date_range_start,
            date_range_end=date_range_end,
            scrim_session_id=scrim_session_id,
        )
    ).unique().all()

    participants = [
        participant
        for battle in battles
        for participant in battle.participants
    ]

    player_stats = build_all_player_stats(
        db=db,
        participants=participants,
        minimum_battles=minimum_battles,
    )

    battles_played = len(battles)
    participant_entries = len(participants)
    survival_participants = [
        participant for participant in participants if participant.survival_known
    ]
    spot_participants = [
        participant for participant in participants if participant.spots_known
    ]

    return TeamStats(
        team_id=team.id,
        team_name=team.name,
        battles_played=battles_played,
        participant_entries=participant_entries,
        average_damage=(
            sum(participant.damage_dealt for participant in participants) / participant_entries
            if participant_entries
            else 0.0
        ),
        survival_rate=rate(participant.survived for participant in survival_participants),
        survival_entries=len(survival_participants),
        win_rate=rate(battle.result == "win" for battle in battles),
        average_spots=(
            sum(participant.spots for participant in spot_participants) / len(spot_participants)
            if spot_participants
            else 0.0
        ),
        spot_entries=len(spot_participants),
        player_stats=player_stats,
        meets_minimum_battles=battles_played >= minimum_battles,
    )


def build_all_player_stats(
    *,
    db: Session,
    participants: list[BattleParticipant],
    minimum_battles: int,
) -> list[PlayerStats]:
    participants_by_player_id: dict[str, list[BattleParticipant]] = {}
    for participant in participants:
        participants_by_player_id.setdefault(participant.player_id, []).append(participant)

    stats: list[PlayerStats] = []
    for player_id, player_participants in participants_by_player_id.items():
        player = db.get(Player, player_id)
        if player is None:
            continue
        stats.append(
            build_player_stats(
                player=player,
                participants=player_participants,
                minimum_battles=minimum_battles,
            )
        )

    return sorted(stats, key=lambda item: (-item.average_damage, item.nickname))


def apply_team_battle_filters(
    query,
    *,
    date_range_start: datetime | None = None,
    date_range_end: datetime | None = None,
    scrim_session_id: str | None = None,
):
    if scrim_session_id is not None:
        query = query.where(Battle.scrim_session_id == scrim_session_id)
    if date_range_start is not None:
        query = query.where(Battle.battle_started_at >= date_range_start)
    if date_range_end is not None:
        query = query.where(Battle.battle_started_at <= date_range_end)
    return query
