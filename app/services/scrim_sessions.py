from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import ScrimSession


class ScrimSessionError(RuntimeError):
    pass


def get_scrim_session_by_name(
    *,
    db: Session,
    team_id: str,
    name: str,
) -> ScrimSession | None:
    normalized_name = normalize_scrim_session_name(name)
    return db.scalar(
        select(ScrimSession).where(
            ScrimSession.team_id == team_id,
            ScrimSession.name == normalized_name,
        )
    )


def list_scrim_session_names(
    *,
    db: Session,
    team_id: str,
    search: str = "",
    limit: int = 25,
) -> list[str]:
    query = (
        select(ScrimSession)
        .where(ScrimSession.team_id == team_id)
        .order_by(ScrimSession.created_at.desc())
        .limit(limit)
    )
    sessions = db.scalars(query).all()
    normalized_search = search.strip().casefold()
    names = [session.name for session in sessions]
    if normalized_search:
        names = [name for name in names if normalized_search in name.casefold()]
    return names[:limit]


def get_or_create_scrim_session(
    *,
    db: Session,
    team_id: str,
    name: str,
    started_at: datetime | None = None,
) -> ScrimSession:
    normalized_name = normalize_scrim_session_name(name)
    existing = get_scrim_session_by_name(db=db, team_id=team_id, name=normalized_name)
    if existing is not None:
        return existing

    session = ScrimSession(team_id=team_id, name=normalized_name, started_at=started_at)
    db.add(session)
    db.commit()
    db.refresh(session)
    return session


def normalize_scrim_session_name(name: str) -> str:
    normalized_name = name.strip()
    if not normalized_name:
        raise ScrimSessionError("Scrim name cannot be empty.")
    return normalized_name
