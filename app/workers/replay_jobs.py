import logging
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.db.models import ReplayUpload
from app.db.session import SessionLocal
from app.parser.factory import get_replay_parser
from app.parser.persistence import save_parsed_replay
from app.parser.replay_parser import ReplayParser


class ReplayProcessingError(RuntimeError):
    pass


logger = logging.getLogger(__name__)


def mark_upload_failed(db: Session, replay_upload: ReplayUpload, exc: Exception) -> None:
    replay_upload.status = "failed"
    replay_upload.error_message = f"Replay processing failed: {exc}"
    replay_upload.processed_at = datetime.now(UTC)
    db.commit()
    logger.exception(
        "Replay upload failed",
        extra={
            "upload_id": replay_upload.id,
            "team_id": replay_upload.team_id,
            "storage_path": replay_upload.storage_path,
        },
    )


def process_replay_upload_with_session(
    *,
    db: Session,
    replay_upload_id: str,
    parser: ReplayParser | None = None,
    scrim_session_id: str | None = None,
) -> str:
    replay_upload = db.get(ReplayUpload, replay_upload_id)
    if replay_upload is None:
        raise ReplayProcessingError(f"Replay upload was not found: {replay_upload_id}")

    replay_upload.status = "processing"
    replay_upload.error_message = None
    db.commit()
    db.refresh(replay_upload)

    parser = parser or get_replay_parser()
    try:
        logger.info(
            "Replay upload processing started",
            extra={"upload_id": replay_upload.id, "storage_path": replay_upload.storage_path},
        )
        parsed_replay = parser.parse(replay_upload.storage_path)
        battle = save_parsed_replay(
            db=db,
            replay_upload_id=replay_upload.id,
            parsed_replay=parsed_replay,
            scrim_session_id=scrim_session_id or replay_upload.scrim_session_id,
        )
        replay_upload.status = "processed"
        replay_upload.error_message = None
        replay_upload.processed_at = datetime.now(UTC)
        db.commit()
        logger.info(
            "Replay upload processed",
            extra={"upload_id": replay_upload.id, "battle_id": battle.id},
        )
        return battle.id
    except Exception as exc:
        mark_upload_failed(db, replay_upload, exc)
        raise


def process_replay_upload(replay_upload_id: str) -> str:
    with SessionLocal() as db:
        return process_replay_upload_with_session(
            db=db,
            replay_upload_id=replay_upload_id,
        )
