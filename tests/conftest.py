"""Shared fixtures for the API tests: a fresh database, emails kept in memory, and
browser-like clients that keep cookies and send the CSRF header like the web app."""
import os
import re

import pytest
from fastapi.testclient import TestClient

PASSWORD = "copper kettle midnight lantern"


class Browser(TestClient):
    """Keeps cookies and sends X-CSRF-Token on requests that change something, like the web app."""

    def request(self, method, url, *args, **kwargs):
        if method.upper() in {"POST", "PUT", "PATCH", "DELETE"}:
            if "bizsim_csrf" not in self.cookies:
                super().request("GET", "/api/v1/auth/csrf")
            headers = dict(kwargs.pop("headers", None) or {})
            headers.setdefault("X-CSRF-Token", self.cookies.get("bizsim_csrf", ""))
            kwargs["headers"] = headers
        return super().request(method, url, *args, **kwargs)


def emails_to(address: str):
    from src.api.mail import OUTBOX
    return [m for m in OUTBOX if m["To"] == address]


def link_token(address: str, path: str) -> str:
    """The token from the newest email to `address` with a link to `path`."""
    for m in reversed(emails_to(address)):
        body = m.get_body(preferencelist=("plain",)).get_content()
        found = re.search(rf"{re.escape(path)}\?token=([\w-]+)", body)
        if found:
            return found.group(1)
    raise AssertionError(f"no email to {address} with a {path} link")


@pytest.fixture(scope="module")
def app(tmp_path_factory):
    url = os.environ.get("BIZSIM_TEST_DATABASE_URL") or f"sqlite:///{tmp_path_factory.mktemp('db')}/test.db"
    os.environ.update(BIZSIM_DATABASE_URL=url, BIZSIM_QUEUE_MODE="sync", BIZSIM_SECRET_KEY="t" * 48,
                      BIZSIM_COOKIE_SECURE="false", BIZSIM_MAIL_BACKEND="memory",
                      BIZSIM_CHECK_BREACHED_PASSWORDS="false", BIZSIM_DAILY_SIMULATIONS="1000",
                      BIZSIM_APP_URL="http://app.test")
    from src.api import db, queue, ratelimit, settings
    from src.api.mail import OUTBOX
    settings.get_settings.cache_clear()
    db.get_engine.cache_clear()
    queue._redis_queue.cache_clear()
    ratelimit.reset_all_memory()
    OUTBOX.clear()
    from src.api.models import Base
    engine = db.get_engine()
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    from src.api.seed import seed
    seed()
    from src.api.main import create_app
    yield create_app()
    Base.metadata.drop_all(engine)
    settings.get_settings.cache_clear()
    db.get_engine.cache_clear()


@pytest.fixture(scope="module")
def make_user(app):
    """Sign up through the API, confirm the email from the emailed link, and log in."""
    def make(email: str, name: str = "Test Person", verify: bool = True, login: bool = True) -> Browser:
        c = Browser(app)
        r = c.post("/api/v1/auth/signup", json={"email": email, "name": name, "password": PASSWORD})
        assert r.status_code == 202, r.text
        if verify:
            assert c.post("/api/v1/auth/verify-email",
                          json={"token": link_token(email, "/verify-email")}).status_code == 200
        if login:
            r = c.post("/api/v1/auth/login", json={"email": email, "password": PASSWORD})
            assert r.status_code == 200, r.text
        return c
    return make


@pytest.fixture(scope="module")
def api(make_user):
    """A logged-in user with a confirmed email."""
    return make_user("owner@example.com", "Olive Owner")


@pytest.fixture(autouse=True)
def fresh_rate_limits():
    """Every test comes from the same address, so each starts with fresh attempt counters."""
    from src.api import ratelimit
    ratelimit.reset_all_memory()
