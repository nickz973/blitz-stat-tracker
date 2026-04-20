from datetime import UTC, datetime

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.core.config import get_settings
from app.db.models import (
    Base,
    Battle,
    BattleParticipant,
    PerformanceScore,
    Player,
    ReplayUpload,
    ScrimSession,
    Team,
    TeamPlayer,
)


@pytest.fixture
def db_session():
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)

    with Session() as session:
        yield session

    Base.metadata.drop_all(engine)


def test_can_insert_and_query_full_scrim_chain(db_session):
    team = Team(name="Blitz Testers", discord_guild_id="123456789")
    player = Player(nickname="TestPlayer", wargaming_account_id="987654321")
    team_player = TeamPlayer(team=team, player=player)
    upload = ReplayUpload(
        team=team,
        uploaded_by_discord_id="555",
        original_filename="scrim.wotbreplay",
        storage_path="storage/replays/scrim.wotbreplay",
    )
    scrim_session = ScrimSession(
        team=team,
        name="Tuesday Scrims",
        started_at=datetime(2026, 4, 14, 20, 0, tzinfo=UTC),
    )
    battle = Battle(
        replay_upload=upload,
        scrim_session=scrim_session,
        map_name="Middleburg",
        battle_started_at=datetime(2026, 4, 14, 20, 5, tzinfo=UTC),
        result="win",
        tier=10,
        game_mode="scrim",
    )
    participant = BattleParticipant(
        battle=battle,
        player=player,
        team_side="ally",
        tank_name="T110E5",
        tank_class="heavy",
        damage_dealt=3210,
        kills=2,
        survived=True,
        spots=1,
        result="win",
    )
    score = PerformanceScore(
        team=team,
        player=player,
        score=86.5,
        damage_index=1.2,
        survival_index=1.0,
        spotting_index=0.8,
        win_index=1.0,
        consistency_index=0.9,
        kill_index=1.3,
        battles_counted=1,
    )

    db_session.add_all(
        [
            team,
            player,
            team_player,
            upload,
            scrim_session,
            battle,
            participant,
            score,
        ]
    )
    db_session.commit()

    stored_team = db_session.scalar(select(Team).where(Team.name == "Blitz Testers"))
    stored_player = db_session.scalar(select(Player).where(Player.nickname == "TestPlayer"))

    assert stored_team is not None
    assert stored_player is not None
    assert stored_team.players[0].player.nickname == "TestPlayer"
    assert stored_team.replay_uploads[0].status == "pending"
    assert stored_team.scrim_sessions[0].battles[0].participants[0].damage_dealt == 3210
    assert stored_player.performance_scores[0].score == 86.5


def test_alembic_initial_migration_runs(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "sqlite+pysqlite:///:memory:")
    get_settings.cache_clear()

    try:
        engine = create_engine("sqlite+pysqlite:///:memory:")
        with engine.begin() as connection:
            config = Config("alembic.ini")
            config.attributes["connection"] = connection
            command.upgrade(config, "head")

            table_names = {
                row[0]
                for row in connection.exec_driver_sql(
                    "select name from sqlite_master where type = 'table'"
                )
            }

        assert "teams" in table_names
        assert "players" in table_names
        assert "battle_participants" in table_names
        assert "performance_scores" in table_names
    finally:
        get_settings.cache_clear()
