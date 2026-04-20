import io
from pathlib import Path
from zipfile import BadZipFile, ZipFile

from fastapi import UploadFile
from sqlalchemy.orm import Session

from app.db.models import ReplayUpload

ALLOWED_REPLAY_EXTENSIONS = {".wotbreplay"}
CHUNK_SIZE = 1024 * 1024
MAX_ZIP_MEMBER_BYTES = 1024 * 1024 * 100


class UploadValidationError(ValueError):
    pass


def validate_replay_filename(filename: str) -> None:
    if not filename:
        raise UploadValidationError("Replay upload must include a filename.")

    suffix = Path(filename).suffix.lower()
    if suffix not in ALLOWED_REPLAY_EXTENSIONS:
        allowed = ", ".join(sorted(ALLOWED_REPLAY_EXTENSIONS))
        raise UploadValidationError(f"Unsupported replay file type. Allowed: {allowed}.")


def extract_replays_from_zip(
    *,
    content: bytes,
    max_replay_count: int,
    max_replay_bytes: int,
) -> list[tuple[str, bytes]]:
    try:
        archive = ZipFile(io.BytesIO(content))
    except BadZipFile as exc:
        raise UploadValidationError("Batch upload must be a valid .zip file.") from exc

    replay_files: list[tuple[str, bytes]] = []
    with archive:
        for info in archive.infolist():
            if info.is_dir():
                continue
            filename = Path(info.filename).name
            if not filename:
                continue
            if Path(filename).suffix.lower() != ".wotbreplay":
                continue
            if len(replay_files) >= max_replay_count:
                raise UploadValidationError(
                    f"Batch upload can include at most {max_replay_count} replay files."
                )
            if info.file_size > max_replay_bytes or info.file_size > MAX_ZIP_MEMBER_BYTES:
                raise UploadValidationError(
                    f"Replay file is too large: {filename}. "
                    f"Maximum size is {max_replay_bytes} bytes."
                )
            replay_content = archive.read(info)
            if not replay_content:
                raise UploadValidationError(f"Replay file cannot be empty: {filename}.")
            replay_files.append((filename, replay_content))

    if not replay_files:
        raise UploadValidationError("Batch upload zip did not contain any .wotbreplay files.")

    return replay_files


def safe_filename(filename: str) -> str:
    name = Path(filename).name
    return "".join(
        character if character.isalnum() or character in ".-_" else "_" for character in name
    )


async def store_replay_file(
    *,
    upload: UploadFile,
    storage_root: str,
    team_id: str,
    upload_id: str,
    max_bytes: int,
) -> tuple[str, int]:
    validate_replay_filename(upload.filename or "")

    target_dir = Path(storage_root) / team_id
    target_dir.mkdir(parents=True, exist_ok=True)
    filename = safe_filename(upload.filename or "replay.wotbreplay")
    target_path = target_dir / f"{upload_id}_{filename}"

    bytes_written = 0
    try:
        with target_path.open("wb") as output:
            while chunk := await upload.read(CHUNK_SIZE):
                bytes_written += len(chunk)
                if bytes_written > max_bytes:
                    raise UploadValidationError(
                        f"Replay file is too large. Maximum size is {max_bytes} bytes."
                    )
                output.write(chunk)
    except Exception:
        target_path.unlink(missing_ok=True)
        raise
    finally:
        await upload.close()

    if bytes_written == 0:
        target_path.unlink(missing_ok=True)
        raise UploadValidationError("Replay file cannot be empty.")

    return str(target_path), bytes_written


def store_replay_bytes(
    *,
    content: bytes,
    original_filename: str,
    storage_root: str,
    team_id: str,
    upload_id: str,
    max_bytes: int,
) -> tuple[str, int]:
    validate_replay_filename(original_filename)
    if not content:
        raise UploadValidationError("Replay file cannot be empty.")
    if len(content) > max_bytes:
        raise UploadValidationError(f"Replay file is too large. Maximum size is {max_bytes} bytes.")

    target_dir = Path(storage_root) / team_id
    target_dir.mkdir(parents=True, exist_ok=True)
    target_path = target_dir / f"{upload_id}_{safe_filename(original_filename)}"
    target_path.write_bytes(content)
    return str(target_path), len(content)


def create_replay_upload_record(
    *,
    db: Session,
    upload_id: str,
    team_id: str,
    uploaded_by_discord_id: str | None,
    original_filename: str,
    storage_path: str,
    scrim_session_id: str | None = None,
) -> ReplayUpload:
    replay_upload = ReplayUpload(
        id=upload_id,
        team_id=team_id,
        scrim_session_id=scrim_session_id,
        uploaded_by_discord_id=uploaded_by_discord_id,
        original_filename=original_filename,
        storage_path=storage_path,
        status="pending",
    )
    db.add(replay_upload)
    db.commit()
    db.refresh(replay_upload)
    return replay_upload
