from app.workers.queue import (
    REPLAY_QUEUE_NAME,
    decode_job,
    encode_job,
    enqueue_replay_processing,
    pop_replay_processing_job,
)


class FakeRedis:
    def __init__(self) -> None:
        self.items: list[str] = []

    def rpush(self, queue_name: str, payload: str) -> None:
        assert queue_name == REPLAY_QUEUE_NAME
        self.items.append(payload)

    def blpop(self, queue_name: str, timeout: int):
        assert queue_name == REPLAY_QUEUE_NAME
        assert timeout == 5
        if not self.items:
            return None
        return queue_name, self.items.pop(0)


def test_enqueue_and_pop_replay_processing_job():
    redis = FakeRedis()

    job_id = enqueue_replay_processing("upload-123", redis_connection=redis)
    job = pop_replay_processing_job(redis_connection=redis)

    assert job is not None
    assert job.id == job_id
    assert job.replay_upload_id == "upload-123"


def test_pop_replay_processing_job_returns_none_when_empty():
    assert pop_replay_processing_job(redis_connection=FakeRedis()) is None


def test_job_encoding_round_trip():
    redis = FakeRedis()
    job_id = enqueue_replay_processing("upload-456", redis_connection=redis)

    payload = redis.items[0]
    decoded = decode_job(encode_job(decode_job(payload)))

    assert decoded.id == job_id
    assert decoded.replay_upload_id == "upload-456"
