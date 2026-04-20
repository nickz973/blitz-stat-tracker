from datetime import UTC, datetime

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.db.models import (
    Base,
    Battle,
    BattleParticipant,
    PerformanceScore,
    Player,
    ReplayUpload,
    Team,
)
from app.scoring.calculator import (
    calculate_and_store_performance_score,
    calculate_consistency_index,
    calculate_player_performance_score,
)


@pytest.fixture
def db_session():
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)

    with Session() as session:
        yield session

    Base.metadata.drop_all(engine)


@pytest.fixture
def scoring_fixture(db_session):
    team = Team(name="Scoring Team")
    player_a = Player(nickname="Alpha")
    player_b = Player(nickname="Bravo")
    upload = ReplayUpload(
        team=team,
        original_filename="scoring.wotbreplay",
        storage_path="storage/replays/scoring.wotbreplay",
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


def test_calculate_player_performance_score(scoring_fixture, db_session):
    team, player_a, _player_b = scoring_fixture

    score = calculate_player_performance_score(
        db=db_session,
        team_id=team.id,
        player_id=player_a.id,
        minimum_battles=2,
    )

    assert score is not None
    assert score.battles_counted == 2
    assert score.meets_minimum_battles is True
    assert score.damage_index == pytest.approx(1.0811, abs=0.0001)
    assert score.survival_index == 1.0
    assert score.spotting_index == pytest.approx(0.2857, abs=0.0001)
    assert score.win_index == 1.0
    assert score.consistency_index == 0.5
    assert score.kill_index == pytest.approx(1.3333, abs=0.0001)
    assert score.score == pytest.approx(65.59, abs=0.01)


def test_low_sample_score_is_marked(scoring_fixture, db_session):
    team, player_a, _player_b = scoring_fixture

    score = calculate_player_performance_score(
        db=db_session,
        team_id=team.id,
        player_id=player_a.id,
        minimum_battles=3,
    )

    assert score is not None
    assert score.battles_counted == 2
    assert score.meets_minimum_battles is False


def test_calculate_and_store_performance_score_creates_snapshot(scoring_fixture, db_session):
    team, player_a, _player_b = scoring_fixture

    snapshot = calculate_and_store_performance_score(
        db=db_session,
        team_id=team.id,
        player_id=player_a.id,
        minimum_battles=2,
    )

    stored_snapshot = db_session.scalar(
        select(PerformanceScore).where(PerformanceScore.player_id == player_a.id)
    )

    assert snapshot is not None
    assert stored_snapshot is not None
    assert stored_snapshot.id == snapshot.id
    assert stored_snapshot.battles_counted == 2
    assert stored_snapshot.score == snapshot.score


def test_extreme_score_stays_under_or_at_100(scoring_fixture, db_session):
    team, player_a, _player_b = scoring_fixture

    for participant in player_a.battle_participants:
        participant.damage_dealt = 100_000
        participant.kills = 7
        participant.spots = 10
        participant.survived = True
        participant.result = "win"
    db_session.commit()

    score = calculate_player_performance_score(
        db=db_session,
        team_id=team.id,
        player_id=player_a.id,
        minimum_battles=2,
    )

    assert score is not None
    assert score.damage_index <= 2.0
    assert score.score <= 100.0


def test_consistency_index_handles_edge_cases():
    assert calculate_consistency_index([]) == 0.0
    assert calculate_consistency_index([1000]) == 1.0
    assert calculate_consistency_index([0, 0]) == 0.0
