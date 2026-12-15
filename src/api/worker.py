"""Background worker: runs simulations and first-impression jobs from Redis.

Usage: python -m src.api.worker
"""
import logging

from redis import Redis
from rq import Queue, Worker

from . import service
from .settings import get_settings


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    s = get_settings()
    # load the agents, cards and configs once, before the first job
    service.agents(), service.cards(), service.world_config(), service.engine_config()
    # jobs a previous worker left half done (it was stopped part way) are failed, not left running
    from . import jobs
    from .db import get_engine, session_factory
    with session_factory()() as session:
        jobs.fail_abandoned(session)
    # close that connection before the worker starts forking a copy of itself for each job
    get_engine().dispose()
    connection = Redis.from_url(s.redis_url)
    Worker([Queue(s.queue_name, connection=connection)], connection=connection).work(with_scheduler=False)


if __name__ == "__main__":
    main()
