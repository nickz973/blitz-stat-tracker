from datetime import UTC, datetime

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.models import Base, Battle, BattleParticipant, Player, ReplayUpload, Team
from app.services.players import get_player_stats
from app.services.teams import get_team_stats


@pytest.fixture
def db_session():
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)

    with Session() as session:
        yield session

    Base.metadata.drop_all(engine)


@pytest.fixture
def stat_fixture(db_session):
    team = Team(name="Stats Team")
    player_a = Player(nickname="Alpha")
    player_b = Player(nickname="Bravo")
    upload = ReplayUpload(
        team=team,
        original_filename="stats.wotbreplay",
        storage_path="storage/replays/stats.wotbreplay",
        status="processed",
    )

    battle_one = Battle(
        replay_upload=upload,
        battle_started_at=datetime(2026, 4, 14, 20, 0, tzinfo=UTC),
        result="win",
    )
    battle_one.participants = [
        BattleParticipant(
            player=player_a,
            tank_name="Maus",
            damage_dealt=3000,
            kills=2,
            survived=True,
            spots=1,
            result="win",
        ),
        BattleParticipant(
            player=player_b,
            tank_name="Vickers Light",
            damage_dealt=1200,
            kills=0,
            survived=False,
            spots=4,
            result="win",
        ),
    ]

    battle_two = Battle(
        replay_upload=upload,
        battle_started_at=datetime(2026, 4, 15, 20, 0, tzinfo=UTC),
        result="loss",
    )
    battle_two.participants = [
        BattleParticipant(
            player=player_a,
            tank_name="Maus",
            damage_dealt=1000,
            kills=0,
            survived=False,
            spots=0,
            result="loss",
        ),
        BattleParticipant(
            player=player_b,
            tank_name="Vickers Light",
            damage_dealt=2200,
            kills=1,
            survived=True,
            spots=2,
            result="loss",
        ),
    ]

    db_session.add_all([team, player_a, player_b, upload, battle_one, battle_two])
    db_session.commit()

    return team, player_a, player_b


def test_get_player_stats_calculates_scrim_averages(db_session, stat_fixture):
    team, player_a, _player_b = stat_fixture

    stats = get_player_stats(
        db=db_session,
        team_id=team.id,
        player_id=player_a.id,
        minimum_battles=2,
    )

    assert stats is not None
    assert stats.nickname == "Alpha"
    assert stats.battles_played == 2
    assert stats.average_damage == 2000
    assert stats.average_kills == 1
    assert stats.survival_rate == 0.5
    assert stats.average_spots == 0.5
    assert stats.win_rate == 0.5
    assert stats.most_used_tanks == [("Maus", 2)]
    assert stats.meets_minimum_battles is True


def test_get_player_stats_applies_date_filters(db_session, stat_fixture):
    team, player_a, _player_b = stat_fixture

    stats = get_player_stats(
        db=db_session,
        team_id=team.id,
        player_id=player_a.id,
        date_range_start=datetime(2026, 4, 15, 0, 0, tzinfo=UTC),
    )

    assert stats is not None
    assert stats.battles_played == 1
    assert stats.average_damage == 1000
    assert stats.win_rate == 0.0


def test_get_player_stats_reports_minimum_battle_threshold(db_session, stat_fixture):
    team, player_a, _player_b = stat_fixture

    stats = get_player_stats(
        db=db_session,
        team_id=team.id,
        player_id=player_a.id,
        minimum_battles=3,
    )

    assert stats is not None
    assert stats.battles_played == 2
    assert stats.meets_minimum_battles is False


def test_get_team_stats_calculates_team_aggregates(db_session, stat_fixture):
    team, _player_a, _player_b = stat_fixture

    stats = get_team_stats(
        db=db_session,
        team_id=team.id,
        minimum_battles=2,
    )

    assert stats is not None
    assert stats.team_name == "Stats Team"
    assert stats.battles_played == 2
    assert stats.participant_entries == 4
    assert stats.average_damage == 1850
    assert stats.survival_rate == 0.5
    assert stats.win_rate == 0.5
    assert stats.average_spots == 1.75
    assert stats.meets_minimum_battles is True
    assert [player_stats.nickname for player_stats in stats.player_stats] == ["Alpha", "Bravo"]


def test_get_team_stats_returns_none_for_missing_team(db_session):
    assert get_team_stats(db=db_session, team_id="missing") is None
