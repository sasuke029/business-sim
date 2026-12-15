"""Job queue. In production jobs go to Redis and a worker runs them
(python -m src.api.worker). With BIZSIM_QUEUE_MODE=sync they run straight
away inside the API process, which is for tests and quick local use only."""
from functools import lru_cache

from .settings import get_settings


@lru_cache
def _redis_queue():
    from redis import Redis
    from rq import Queue
    s = get_settings()
    return Queue(s.queue_name, connection=Redis.from_url(s.redis_url), default_timeout=s.job_timeout_seconds)


def enqueue(func, *args) -> str | None:
    """Run `func(*args)` in the background. Returns the queue's job id (None in sync mode)."""
    if get_settings().queue_mode == "sync":
        try:
            func(*args)
        except Exception:          # noqa: BLE001 - the job records its own error on its row
            pass
        return None
    job = _redis_queue().enqueue(func, *args, job_timeout=get_settings().job_timeout_seconds)
    return job.id


def queue_ok() -> bool:
    if get_settings().queue_mode == "sync":
        return True
    try:
        return bool(_redis_queue().connection.ping())
    except Exception:
        return False
