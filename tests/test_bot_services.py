from collections.abc import Generator
from datetime import UTC, datetime
from io import BytesIO
from pathlib import Path
from uuid import uuid4
from zipfile import ZipFile

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.bot.formatting import (
    format_comparison,
    format_leaderboard,
    format_player_report,
    format_team_report,
)
from app.bot.services import (
    BotServiceError,
    compare_players_for_guild,
    get_team_for_discord_guild,
    leaderboard_for_guild,
    player_report_for_guild,
    register_team_for_guild,
    scrim_name_choices_for_guild,
    team_report_for_guild,
    upload_scrim_replay_batch,
)
from app.core.config import get_settings
from app.db.models import Base, Battle, BattleParticipant, Player, ReplayUpload, Team
from app.services.uploads import UploadValidationError


def make_replay_zip(filenames: list[str]) -> bytes:
    archive = BytesIO()
    with ZipFile(archive, "w") as zip_file:
        for filename in filenames:
            zip_file.writestr(filename, b"replay bytes")
    return archive.getvalue()


@pytest.fixture
def db_session(monkeypatch) -> Generator[Session]:
    storage_path = Path("storage") / "bot-tests" / str(uuid4())
    monkeypatch.setenv("REPLAY_STORAGE_PATH", str(storage_path))
    monkeypatch.setenv("MAX_REPLAY_UPLOAD_BYTES", "1024")
    get_settings.cache_clear()

    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine)

    with SessionLocal() as session:
        yield session

    Base.metadata.drop_all(engine)
    get_settings.cache_clear()


@pytest.fixture
def bot_fixture(db_session):
    team = Team(name="Bot Team", discord_guild_id="777")
    player_a = Player(nickname="Alpha")
    player_b = Player(nickname="Bravo")
    upload = ReplayUpload(
        team=team,
        original_filename="bot.wotbreplay",
        storage_path="storage/replays/bot.wotbreplay",
        status="processed",
    )
    battle = Battle(
        replay_upload=upload,
        battle_started_at=datetime(2026, 4, 14, 20, 0, tzinfo=UTC),
        result="win",
    )
    battle.participants = [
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
    db_session.add_all([team, player_a, player_b, upload, battle])
    db_session.commit()
    return team, player_a, player_b


def test_get_team_for_discord_guild(db_session, bot_fixture):
    team, _player_a, _player_b = bot_fixture

    found = get_team_for_discord_guild(db_session, "777")

    assert found.id == team.id


def test_get_team_for_discord_guild_requires_linked_team(db_session):
    with pytest.raises(BotServiceError):
        get_team_for_discord_guild(db_session, "missing")


def test_register_team_for_guild_creates_linked_team(db_session):
    team = register_team_for_guild(
        db=db_session,
        discord_guild_id="999",
        team_name="New Team",
    )

    assert team.name == "New Team"
    assert team.discord_guild_id == "999"
    assert get_team_for_discord_guild(db_session, "999").id == team.id


def test_register_team_for_guild_updates_existing_link(db_session, bot_fixture):
    team, _player_a, _player_b = bot_fixture

    updated_team = register_team_for_guild(
        db=db_session,
        discord_guild_id=team.discord_guild_id,
        team_name="Renamed Team",
    )

    assert updated_team.id == team.id
    assert updated_team.name == "Renamed Team"


def test_player_report_formatting(db_session, bot_fixture):
    _team, player_a, _player_b = bot_fixture

    report = player_report_for_guild(
        db=db_session,
        discord_guild_id="777",
        player=player_a.nickname,
    )
    message = format_player_report(report)

    assert "**Alpha**" in message
    assert "Avg damage: 3000" in message
    assert "Score:" in message


def test_leaderboard_and_team_report_formatting(db_session, bot_fixture):
    _team, _player_a, _player_b = bot_fixture

    leaderboard = leaderboard_for_guild(db=db_session, discord_guild_id="777")
    team_report = team_report_for_guild(db=db_session, discord_guild_id="777")

    assert "Scrim Leaderboard" in format_leaderboard(leaderboard)
    assert "Bot Team Scrim Report" in format_team_report(team_report)


def test_compare_formatting(db_session, bot_fixture):
    _team, player_a, player_b = bot_fixture

    comparison = compare_players_for_guild(
        db=db_session,
        discord_guild_id="777",
        player_a=player_a.nickname,
        player_b=player_b.nickname,
    )

    assert "Alpha vs Bravo" in format_comparison(comparison)


def test_upload_scrim_replay_batch_creates_multiple_uploads(db_session, bot_fixture, monkeypatch):
    team, _player_a, _player_b = bot_fixture
    monkeypatch.setenv("REPLAY_PROCESSING_MODE", "queue")
    get_settings.cache_clear()
    monkeypatch.setattr("app.bot.services.enqueue_replay_processing", lambda upload_id: upload_id)

    archive = BytesIO()
    with ZipFile(archive, "w") as zip_file:
        zip_file.writestr("one.wotbreplay", b"replay one")
        zip_file.writestr("two.wotbreplay", b"replay two")

    results = upload_scrim_replay_batch(
        db=db_session,
        discord_guild_id=team.discord_guild_id,
        uploaded_by_discord_id="42",
        filename="scrims.zip",
        content=archive.getvalue(),
    )

    assert [result.filename for result in results] == ["one.wotbreplay", "two.wotbreplay"]
    assert len({result.upload_id for result in results}) == 2


def test_upload_scrim_replay_batch_rejects_more_than_limit(
    db_session,
    bot_fixture,
    monkeypatch,
):
    team, _player_a, _player_b = bot_fixture
    monkeypatch.setenv("MAX_BATCH_REPLAY_UPLOAD_COUNT", "2")
    get_settings.cache_clear()

    archive = BytesIO()
    with ZipFile(archive, "w") as zip_file:
        zip_file.writestr("one.wotbreplay", b"replay one")
        zip_file.writestr("two.wotbreplay", b"replay two")
        zip_file.writestr("three.wotbreplay", b"replay three")

    with pytest.raises(UploadValidationError, match="at most 2"):
        upload_scrim_replay_batch(
            db=db_session,
            discord_guild_id=team.discord_guild_id,
            uploaded_by_discord_id="42",
            filename="scrims.zip",
            content=archive.getvalue(),
        )


def test_scrim_named_batch_upload_uses_one_session(
    db_session,
    bot_fixture,
    monkeypatch,
):
    team, _player_a, _player_b = bot_fixture
    monkeypatch.setenv("REPLAY_PROCESSING_MODE", "inline")
    get_settings.cache_clear()
    battle_ids = iter(["battle-one", "battle-two"])
    captured_sessions: list[str | None] = []

    def fake_process(**kwargs):
        captured_sessions.append(kwargs["scrim_session_id"])
        return next(battle_ids)

    monkeypatch.setattr("app.bot.services.process_replay_upload_with_session", fake_process)

    archive = BytesIO()
    with ZipFile(archive, "w") as zip_file:
        zip_file.writestr("one.wotbreplay", b"replay one")
        zip_file.writestr("two.wotbreplay", b"replay two")

    results = upload_scrim_replay_batch(
        db=db_session,
        discord_guild_id=team.discord_guild_id,
        uploaded_by_discord_id="42",
        filename="scrims.zip",
        content=archive.getvalue(),
        scrim_name="4/18 Scrim",
    )

    assert len(results) == 2
    assert len(set(captured_sessions)) == 1
    assert captured_sessions[0] is not None


def test_scrim_name_choices_for_guild_returns_matching_sessions(
    db_session,
    bot_fixture,
    monkeypatch,
):
    team, _player_a, _player_b = bot_fixture
    monkeypatch.setenv("REPLAY_PROCESSING_MODE", "queue")
    get_settings.cache_clear()
    monkeypatch.setattr("app.bot.services.enqueue_replay_processing", lambda upload_id: upload_id)

    upload_scrim_replay_batch(
        db=db_session,
        discord_guild_id=team.discord_guild_id,
        uploaded_by_discord_id="42",
        filename="scrims.zip",
        content=make_replay_zip(["4-18-one.wotbreplay"]),
        scrim_name="4/18 Scrim",
    )
    upload_scrim_replay_batch(
        db=db_session,
        discord_guild_id=team.discord_guild_id,
        uploaded_by_discord_id="42",
        filename="scrims.zip",
        content=make_replay_zip(["4-19-one.wotbreplay"]),
        scrim_name="4/19 Scrim",
    )

    assert scrim_name_choices_for_guild(
        db=db_session,
        discord_guild_id=team.discord_guild_id,
        search="4/18",
    ) == ["4/18 Scrim"]
