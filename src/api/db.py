"""Database engine and sessions."""
import os
from collections.abc import Iterator
from functools import lru_cache

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from .settings import get_settings


@lru_cache
def get_engine(url: str | None = None) -> Engine:
    url = url or get_settings().database_url
    kwargs = {"pool_pre_ping": True}
    if url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False}
    else:
        kwargs.update(pool_size=5, max_overflow=10)
    engine = create_engine(url, **kwargs)
    _ENGINES.append(engine)
    return engine


_ENGINES: list[Engine] = []


def _forget_connections_in_child() -> None:
    """The worker runs every job in a forked copy of itself. A copy must never reuse the
    parent's open database connections: two processes on one connection break it (with
    psycopg: 'prepared statement "_pg3_0" already exists'). dispose(close=False) drops the
    copy's pool without closing the parent's connections, so the job opens fresh ones."""
    for engine in _ENGINES:
        engine.dispose(close=False)


if hasattr(os, "register_at_fork"):                        # not on Windows, which doesn't fork
    os.register_at_fork(after_in_child=_forget_connections_in_child)


def session_factory(url: str | None = None) -> sessionmaker:
    return sessionmaker(bind=get_engine(url), expire_on_commit=False)


def get_session() -> Iterator[Session]:
    """FastAPI dependency: one session per request."""
    with session_factory()() as session:
        yield session
