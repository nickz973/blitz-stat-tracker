from __future__ import annotations

import json
from dataclasses import dataclass
from uuid import uuid4

from redis import Redis

from app.core.config import get_settings

REPLAY_QUEUE_NAME = "replay-processing"


@dataclass(frozen=True)
class ReplayProcessingJob:
    id: str
    replay_upload_id: str


def get_redis_connection() -> Redis:
    return Redis.from_url(get_settings().redis_url)


def encode_job(job: ReplayProcessingJob) -> str:
    return json.dumps({"id": job.id, "replay_upload_id": job.replay_upload_id})


def decode_job(payload: bytes | str) -> ReplayProcessingJob:
    if isinstance(payload, bytes):
        payload = payload.decode("utf-8")
    data = json.loads(payload)
    return ReplayProcessingJob(
        id=data["id"],
        replay_upload_id=data["replay_upload_id"],
    )


def enqueue_replay_processing(
    replay_upload_id: str,
    redis_connection: Redis | None = None,
) -> str:
    redis_connection = redis_connection or get_redis_connection()
    job = ReplayProcessingJob(id=str(uuid4()), replay_upload_id=replay_upload_id)
    redis_connection.rpush(REPLAY_QUEUE_NAME, encode_job(job))
    return job.id


def pop_replay_processing_job(
    redis_connection: Redis | None = None,
    timeout_seconds: int = 5,
) -> ReplayProcessingJob | None:
    redis_connection = redis_connection or get_redis_connection()
    result = redis_connection.blpop(REPLAY_QUEUE_NAME, timeout=timeout_seconds)
    if result is None:
        return None

    _queue_name, payload = result
    return decode_job(payload)
