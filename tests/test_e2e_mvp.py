from collections.abc import Generator
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.dependencies import get_db
from app.core.config import get_settings
from app.db.models import Base, Battle, Player, ReplayUpload, Team
from app.main import app
from app.parser.external_parser import ExternalReplayParser
from app.workers.replay_jobs import process_replay_upload_with_session

REAL_REPLAY_PATH = Path(
    "20260413_2206__KroKoDiIiLY_DZhaviLy_G125_Spz_57_Rh_14182228600660285.wotbreplay"
)
INSPECTOR_PATH = Path.home() / ".cargo" / "bin" / "wotbreplay-inspector.exe"


@pytest.fixture
def e2e_context(
    monkeypatch,
) -> Generator[tuple[TestClient, sessionmaker[Session], Team, list[str]]]:
    queued_upload_ids: list[str] = []
    storage_path = Path("storage") / "e2e-tests" / str(uuid4())
    monkeypatch.setenv("REPLAY_STORAGE_PATH", str(storage_path))
    monkeypatch.setenv("MAX_REPLAY_UPLOAD_BYTES", "52428800")

    def capture_upload_id(upload_id: str) -> str:
        queued_upload_ids.append(upload_id)
        return f"test-job-{len(queued_upload_ids)}"

    monkeypatch.setattr("app.api.routes.replays.enqueue_replay_processing", capture_upload_id)

    class FakeWargamingClient:
        def public_account_summary(self, account_id: str):
            return {
                "account_id": account_id,
                "nickname": "KroKoDiIiLY_DZhaviLy",
                "total_battles": 1000,
                "win_rate": 0.55,
                "average_damage": 1800.0,
            }

    monkeypatch.setattr(
        "app.api.routes.reports.create_wargaming_client",
        lambda: FakeWargamingClient(),
    )
    get_settings.cache_clear()

    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(engine)

    with TestingSessionLocal() as db:
        team = Team(name="E2E MVP Team", discord_guild_id="111222333")
        db.add(team)
        db.commit()
        db.refresh(team)
        team_id = team.id

    def override_get_db() -> Generator[Session]:
        with TestingSessionLocal() as db:
            yield db

    app.dependency_overrides[get_db] = override_get_db

    try:
        with TestingSessionLocal() as db:
            team = db.get(Team, team_id)
            assert team is not None
            yield TestClient(app), TestingSessionLocal, team, queued_upload_ids
    finally:
        app.dependency_overrides.clear()
        get_settings.cache_clear()


@pytest.mark.skipif(not REAL_REPLAY_PATH.exists(), reason="Real replay fixture is not present")
@pytest.mark.skipif(not INSPECTOR_PATH.exists(), reason="wotbreplay-inspector is not installed")
def test_real_replay_mvp_flow_upload_process_and_report(e2e_context):
    client, SessionLocal, team, queued_upload_ids = e2e_context
    replay_bytes = REAL_REPLAY_PATH.read_bytes()

    for index in range(5):
        response = client.post(
            f"/teams/{team.id}/replays",
            files={
                "file": (
                    f"scrim-{index}.wotbreplay",
                    replay_bytes,
                    "application/octet-stream",
                )
            },
            data={"uploaded_by_discord_id": "555555555"},
        )

        assert response.status_code == 201
        assert response.json()["status"] == "pending"

    assert len(queued_upload_ids) == 5

    parser = ExternalReplayParser(
        [str(INSPECTOR_PATH), "battle-results"],
        parser_version="0.1.2",
    )
    with SessionLocal() as db:
        for upload_id in queued_upload_ids:
            battle_id = process_replay_upload_with_session(
                db=db,
                replay_upload_id=upload_id,
                parser=parser,
            )
            assert db.get(Battle, battle_id) is not None

        uploads = db.scalars(select(ReplayUpload).order_by(ReplayUpload.created_at)).all()
        author = db.scalar(select(Player).where(Player.nickname == "KroKoDiIiLY_DZhaviLy"))
        players = db.scalars(select(Player).order_by(Player.nickname)).all()

    assert [upload.status for upload in uploads] == ["processed"] * 5
    assert author is not None
    assert author.wargaming_account_id == "1015031106"
    assert len(players) == 7

    latest_report = client.get(f"/teams/{team.id}/reports/latest?minimum_battles=5")
    assert latest_report.status_code == 200
    latest_body = latest_report.json()
    assert latest_body["team_stats"]["battles_played"] == 5
    assert latest_body["team_stats"]["participant_entries"] == 35
    assert latest_body["team_stats"]["win_rate"] == 1.0
    assert len(latest_body["leaderboard"]) == 7

    player_report = client.get(
        f"/teams/{team.id}/players/{author.id}/stats?minimum_battles=5&include_public=true"
    )
    assert player_report.status_code == 200
    player_body = player_report.json()
    assert player_body["stats"]["battles_played"] == 5
    assert player_body["stats"]["average_damage"] == 3267
    assert player_body["stats"]["meets_minimum_battles"] is True
    assert player_body["performance_score"]["battles_counted"] == 5
    assert player_body["public_stats"] is not None

    leaderboard = client.get(f"/teams/{team.id}/leaderboard?minimum_battles=5")
    assert leaderboard.status_code == 200
    assert len(leaderboard.json()) == 7

    comparison = client.get(
        f"/teams/{team.id}/compare?player_a={players[0].nickname}&player_b={players[1].nickname}"
        "&minimum_battles=5"
    )
    assert comparison.status_code == 200
