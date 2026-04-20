import argparse
import time

from app.workers.queue import pop_replay_processing_job
from app.workers.replay_jobs import process_replay_upload


def run_replay_worker_once(timeout_seconds: int = 5) -> str | None:
    job = pop_replay_processing_job(timeout_seconds=timeout_seconds)
    if job is None:
        return None
    return process_replay_upload(job.replay_upload_id)


def run_replay_worker(*, timeout_seconds: int = 5, idle_sleep_seconds: float = 1.0) -> None:
    while True:
        result = run_replay_worker_once(timeout_seconds=timeout_seconds)
        if result is None:
            time.sleep(idle_sleep_seconds)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the replay-processing worker.")
    parser.add_argument("--once", action="store_true", help="Process at most one queued replay.")
    parser.add_argument("--timeout", type=int, default=5)
    args = parser.parse_args()

    if args.once:
        run_replay_worker_once(timeout_seconds=args.timeout)
        return

    run_replay_worker(timeout_seconds=args.timeout)


if __name__ == "__main__":
    main()
