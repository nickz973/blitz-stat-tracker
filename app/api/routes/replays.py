import logging
from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.dependencies import get_db
from app.core.config import get_settings
from app.db.models import Team
from app.services.uploads import (
    UploadValidationError,
    create_replay_upload_record,
    store_replay_file,
    validate_replay_filename,
)
from app.workers.queue import enqueue_replay_processing

router = APIRouter(prefix="/teams/{team_id}/replays", tags=["replays"])
logger = logging.getLogger(__name__)


class ReplayUploadResponse(BaseModel):
    id: str
    team_id: str
    original_filename: str
    storage_path: str
    status: str
    bytes_stored: int
    processing_job_id: str | None = None


@router.post("", response_model=ReplayUploadResponse, status_code=status.HTTP_201_CREATED)
async def upload_replay(
    team_id: str,
    file: Annotated[UploadFile, File()],
    db: Annotated[Session, Depends(get_db)],
    uploaded_by_discord_id: Annotated[str | None, Form()] = None,
) -> ReplayUploadResponse:
    settings = get_settings()

    team = db.get(Team, team_id)
    if team is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Team was not found.",
        )

    try:
        validate_replay_filename(file.filename or "")
        upload_id = str(uuid4())
        storage_path, bytes_stored = await store_replay_file(
            upload=file,
            storage_root=settings.replay_storage_path,
            team_id=team_id,
            upload_id=upload_id,
            max_bytes=settings.max_replay_upload_bytes,
        )
    except UploadValidationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    replay_upload = create_replay_upload_record(
        db=db,
        upload_id=upload_id,
        team_id=team_id,
        uploaded_by_discord_id=uploaded_by_discord_id,
        original_filename=file.filename or "replay.wotbreplay",
        storage_path=storage_path,
    )
    processing_job_id = enqueue_replay_processing(replay_upload.id)
    logger.info(
        "Replay upload queued",
        extra={
            "team_id": team_id,
            "upload_id": replay_upload.id,
            "job_id": processing_job_id,
            "filename": replay_upload.original_filename,
        },
    )

    return ReplayUploadResponse(
        id=replay_upload.id,
        team_id=replay_upload.team_id,
        original_filename=replay_upload.original_filename,
        storage_path=replay_upload.storage_path,
        status=replay_upload.status,
        bytes_stored=bytes_stored,
        processing_job_id=processing_job_id,
    )
