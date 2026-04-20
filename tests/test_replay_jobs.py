from pathlib import Path

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.core.config import get_settings
from app.db.models import Base, Battle, Player, ReplayUpload, Team
from app.parser.replay_parser import ReplayParserError
from app.workers.replay_jobs import ReplayProcessingError, process_replay_upload_with_session


@pytest.fixture
def db_session(monkeypatch):
    monkeypatch.setenv("REPLAY_PARSER_MODE", "fake")
    get_settings.cache_clear()
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)

    with Session() as session:
        yield session

    Base.metadata.drop_all(engine)
    get_settings.cache_clear()


def create_replay_upload(db_session, storage_path: str) -> ReplayUpload:
    team = Team(name="Worker Test Team")
    upload = ReplayUpload(
        team=team,
        original_filename="worker-test.wotbreplay",
        storage_path=storage_path,
    )
    db_session.add(upload)
    db_session.commit()
    db_session.refresh(upload)
    return upload


def test_process_replay_upload_marks_processed_and_saves_battle_data(db_session):
    replay_path = Path("storage") / "test-fixtures" / "worker-success.wotbreplay"
    replay_path.parent.mkdir(parents=True, exist_ok=True)
    replay_path.write_bytes(b"fake replay bytes")
    upload = create_replay_upload(db_session, str(replay_path))

    battle_id = process_replay_upload_with_session(
        db=db_session,
        replay_upload_id=upload.id,
    )

    db_session.refresh(upload)
    battle = db_session.get(Battle, battle_id)
    players = db_session.scalars(select(Player).order_by(Player.nickname)).all()

    assert upload.status == "processed"
    assert upload.error_message is None
    assert upload.processed_at is not None
    assert battle is not None
    assert battle.map_name == "Middleburg"
    assert len(battle.participants) == 2
    assert [player.nickname for player in players] == ["FakeHeavy", "FakeScout"]


def test_process_replay_upload_marks_failed_when_parser_fails(db_session):
    upload = create_replay_upload(db_session, "missing-file.wotbreplay")

    with pytest.raises(ReplayParserError):
        process_replay_upload_with_session(
            db=db_session,
            replay_upload_id=upload.id,
        )

    db_session.refresh(upload)

    assert upload.status == "failed"
    assert "does not exist" in upload.error_message
    assert upload.processed_at is not None


def test_process_replay_upload_requires_existing_upload(db_session):
    with pytest.raises(ReplayProcessingError):
        process_replay_upload_with_session(
            db=db_session,
            replay_upload_id="missing-upload-id",
        )
