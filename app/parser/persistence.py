from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Battle, BattleParticipant, Player, ReplayUpload
from app.parser.replay_parser import ParsedParticipant, ParsedReplay


class ParsedReplayPersistenceError(RuntimeError):
    pass


def get_or_create_player(db: Session, participant: ParsedParticipant) -> Player:
    player = None
    if participant.wargaming_account_id:
        player = db.scalar(
            select(Player).where(Player.wargaming_account_id == participant.wargaming_account_id)
        )

    if player is None:
        player = db.scalar(select(Player).where(Player.nickname == participant.nickname))

    if player is not None:
        if participant.wargaming_account_id and player.wargaming_account_id is None:
            player.wargaming_account_id = participant.wargaming_account_id
        return player

    player = Player(
        nickname=participant.nickname,
        wargaming_account_id=participant.wargaming_account_id,
    )
    db.add(player)
    db.flush()
    return player


def save_parsed_replay(
    *,
    db: Session,
    replay_upload_id: str,
    parsed_replay: ParsedReplay,
    scrim_session_id: str | None = None,
) -> Battle:
    replay_upload = db.get(ReplayUpload, replay_upload_id)
    if replay_upload is None:
        raise ParsedReplayPersistenceError(f"Replay upload was not found: {replay_upload_id}")

    battle = Battle(
        replay_upload_id=replay_upload_id,
        scrim_session_id=scrim_session_id,
        map_name=parsed_replay.battle.map_name,
        battle_started_at=parsed_replay.battle.battle_started_at,
        result=parsed_replay.battle.result,
        tier=parsed_replay.battle.tier,
        game_mode=parsed_replay.battle.game_mode,
        parser_name=parsed_replay.parser_name,
        parser_version=parsed_replay.parser_version,
    )
    db.add(battle)
    db.flush()

    participants = parsed_replay.participants
    if parsed_replay.own_team_side is not None:
        participants = [
            participant
            for participant in participants
            if participant.team_side == parsed_replay.own_team_side
        ]

    for parsed_participant in participants:
        player = get_or_create_player(db, parsed_participant)
        battle.participants.append(
            BattleParticipant(
                player_id=player.id,
                team_side=parsed_participant.team_side,
                tank_name=parsed_participant.tank_name,
                tank_id=parsed_participant.tank_id,
                tank_class=parsed_participant.tank_class,
                damage_dealt=parsed_participant.damage_dealt,
                kills=parsed_participant.kills,
                survived=parsed_participant.survived,
                survival_known=parsed_participant.survival_known,
                spots=parsed_participant.spots,
                spots_known=parsed_participant.spots_known,
                result=parsed_participant.result,
            )
        )

    db.commit()
    db.refresh(battle)
    return battle
