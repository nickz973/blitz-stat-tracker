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
from app.db.models import Base, ReplayUpload, Team
from app.main import app


@pytest.fixture
def upload_test_context(monkeypatch) -> Generator[tuple[TestClient, sessionmaker[Session], Team]]:
    storage_path = Path("storage") / "test-replays" / str(uuid4())
    monkeypatch.setenv("REPLAY_STORAGE_PATH", str(storage_path))
    monkeypatch.setenv("MAX_REPLAY_UPLOAD_BYTES", "1024")
    monkeypatch.setattr(
        "app.api.routes.replays.enqueue_replay_processing",
        lambda _upload_id: "job-123",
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
        team = Team(name="Upload Test Team", discord_guild_id="987654321")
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
            yield TestClient(app), TestingSessionLocal, team
    finally:
        app.dependency_overrides.clear()
        get_settings.cache_clear()


def test_upload_replay_creates_pending_record(upload_test_context):
    client, SessionLocal, team = upload_test_context

    response = client.post(
        f"/teams/{team.id}/replays",
        files={"file": ("scrim.wotbreplay", b"replay-bytes", "application/octet-stream")},
        data={"uploaded_by_discord_id": "12345"},
    )

    assert response.status_code == 201
    body = response.json()
    assert body["team_id"] == team.id
    assert body["original_filename"] == "scrim.wotbreplay"
    assert body["status"] == "pending"
    assert body["bytes_stored"] == len(b"replay-bytes")
    assert body["processing_job_id"] == "job-123"
    assert Path(body["storage_path"]).exists()

    with SessionLocal() as db:
        replay_upload = db.scalar(select(ReplayUpload).where(ReplayUpload.id == body["id"]))

    assert replay_upload is not None
    assert replay_upload.status == "pending"
    assert replay_upload.uploaded_by_discord_id == "12345"


def test_upload_replay_rejects_unknown_team(upload_test_context):
    client, _SessionLocal, _team = upload_test_context

    response = client.post(
        f"/teams/{uuid4()}/replays",
        files={"file": ("scrim.wotbreplay", b"replay-bytes", "application/octet-stream")},
    )

    assert response.status_code == 404


def test_upload_replay_rejects_bad_extension(upload_test_context):
    client, _SessionLocal, team = upload_test_context

    response = client.post(
        f"/teams/{team.id}/replays",
        files={"file": ("notes.txt", b"not a replay", "text/plain")},
    )

    assert response.status_code == 400
    assert "Unsupported replay file type" in response.json()["detail"]


def test_upload_replay_rejects_oversized_file(upload_test_context):
    client, _SessionLocal, team = upload_test_context

    response = client.post(
        f"/teams/{team.id}/replays",
        files={"file": ("large.wotbreplay", b"x" * 2048, "application/octet-stream")},
    )

    assert response.status_code == 400
    assert "too large" in response.json()["detail"]
