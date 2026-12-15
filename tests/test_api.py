"""API tests. They use SQLite and run jobs inside the test (BIZSIM_QUEUE_MODE=sync), so
they need neither Docker nor Redis. Set BIZSIM_TEST_DATABASE_URL to run them against
PostgreSQL instead, e.g. postgresql+psycopg://bizsim:bizsim@localhost:5432/bizsim_test.
The fixtures (a logged-in user, fresh database) are in conftest.py."""
import json
import os
import uuid

import pytest
import yaml

PIZZA = yaml.safe_load(open("config/businesses/takeaway_pizza.yaml", encoding="utf-8"))
FAST = {"runs": 2, "weeks": 2, "price_response": False, "start_date": "2027-03-01"}


@pytest.fixture(scope="module")
def business_id(api):
    r = api.post("/api/v1/businesses", json=PIZZA)
    assert r.status_code == 201, r.text
    return r.json()["id"]


def test_health_and_options(api):
    assert api.get("/health").json() == {"status": "ok", "database": True, "queue": True, "version": "1.1.0"}
    o = api.get("/api/v1/options").json()
    assert set(o["categories"]) == {"cafe", "takeaway", "restaurant"}
    assert "takeaway_pizza" in o["examples"] and "halal" in o["features"]


def test_create_business_and_read_back(api, business_id):
    b = api.get(f"/api/v1/businesses/{business_id}").json()
    assert b["name"] == "Slice of Heaven" and b["summary"]["price level"].startswith("mid")
    assert api.get("/api/v1/businesses").json()["total"] >= 1


def test_invalid_business_lists_every_problem(api):
    r = api.post("/api/v1/businesses", json={"name": "x", "category": "bakery", "cuisine": "pizza",
                                            "location": "melbourne", "average_spend_per_person": "cheap",
                                            "opening_hours": "4pm"})
    assert r.status_code == 422
    problems = r.json()["problems"]
    assert len(problems) == 4 and any("bakery" in p for p in problems)


def test_world_preview(api, business_id):
    w = api.get(f"/api/v1/businesses/{business_id}/world").json()
    assert len(w["competitors"]) == 10 and w["calendar"]["weeks"] == 12
    assert w["market"]["catchment (adults)"] == 9075


def test_simulation_runs_and_reports(api, business_id):
    r = api.post(f"/api/v1/businesses/{business_id}/simulations", json=FAST)
    assert r.status_code == 202
    sim = api.get(r.json()["links"]["self"]).json()
    assert sim["status"] == "finished" and sim["progress"] == 1.0, sim
    report = api.get(sim["links"]["report"]).json()
    assert list(report["scenarios"]) == ["rules only"] and report["summary_text"].startswith("Slice of Heaven")
    json.dumps(report)
    d = api.get(sim["links"]["decisions"], params={"outcome": "visited", "limit": 5}).json()
    assert d["total"] > 0 and len(d["items"]) == 5 and all(x["outcome"] == "visited" for x in d["items"])
    listed = api.get(f"/api/v1/businesses/{business_id}/simulations").json()
    assert listed["total"] >= 1


def test_world_numbers(api, business_id):
    w = api.get(f"/api/v1/businesses/{business_id}/world").json()
    assert w["catchment_adults"] == 9075 and w["price_level"] == "mid"
    assert 9000 < w["fair_share_weekly_sales"] < 10500 and w["break_even_weekly_sales"] == 11000


def test_list_impressions_empty(api, business_id):
    page = api.get(f"/api/v1/businesses/{business_id}/impressions").json()
    assert page["items"] == [] or page["items"][0]["business_id"] == business_id


def test_people_outcomes(api, business_id):
    sim = api.post(f"/api/v1/businesses/{business_id}/simulations", json=FAST).json()
    p = api.get(f"/api/v1/simulations/{sim['id']}/people").json()
    assert p["version"] == "rules only" and len(p["people"]) == 1288          # everyone in Greater Sydney
    assert sum(p["counts"].values()) == 1288 and p["counts"]["bought"] > 0
    bought = [x for x in p["people"] if x["status"] == "bought"]
    assert all(x["visits"] > 0 and x["first_name"] for x in bought)
    assert api.get(f"/api/v1/simulations/{sim['id']}/people", params={"version": "nope"}).status_code == 404


def test_simulation_limits(api, business_id):
    r = api.post(f"/api/v1/businesses/{business_id}/simulations", json={"runs": 500})
    assert r.status_code == 422 and "runs can be at most" in r.json()["problems"][0]
    assert api.post(f"/api/v1/businesses/{business_id}/simulations", json={"runs": 0}).status_code == 422


def test_report_not_ready_and_not_found(api, business_id):
    from src.api.db import session_factory
    from src.api.models import Simulation
    with session_factory()() as s:
        sim = Simulation(business_id=uuid.UUID(business_id), params=FAST, status="running", progress=0.4)
        s.add(sim)
        s.commit()
        sid = sim.id
    r = api.get(f"/api/v1/simulations/{sid}/report")
    assert r.status_code == 409 and r.json()["detail"] == "simulation is running (40%)"
    assert api.get(f"/api/v1/simulations/{uuid.uuid4()}").status_code == 404
    assert api.get(f"/api/v1/businesses/{uuid.uuid4()}").status_code == 404


def test_abandoned_job_is_marked_failed(api, business_id):
    """A job the worker never finished (it was restarted part way) stops showing as running."""
    from datetime import datetime, timedelta, timezone

    from src.api.db import session_factory
    from src.api.models import Simulation
    long_ago = datetime.now(timezone.utc) - timedelta(hours=3)
    with session_factory()() as s:
        sim = Simulation(business_id=uuid.UUID(business_id), params=FAST, status="running", progress=0.4,
                         started_at=long_ago)
        recent = Simulation(business_id=uuid.UUID(business_id), params=FAST, status="running", progress=0.2,
                            started_at=datetime.now(timezone.utc))
        s.add_all([sim, recent])
        s.commit()
        old_id, recent_id = sim.id, recent.id
    old = api.get(f"/api/v1/simulations/{old_id}").json()
    assert old["status"] == "failed" and "worker stopped" in old["error"]
    assert api.get(f"/api/v1/simulations/{recent_id}").json()["status"] == "running"


@pytest.mark.skipif(not hasattr(os, "fork"), reason="needs fork (Linux, macOS)")
def test_forked_job_does_not_reuse_the_parents_connection(api, tmp_path):
    """The worker forks for every job; the copy must open its own database connections."""
    from sqlalchemy import text

    from src.api.db import get_engine
    engine = get_engine()
    with engine.connect() as c:                       # leaves a connection in the parent's pool
        c.execute(text("select 1"))
    parent_conn = engine.pool.checkedin()
    assert parent_conn >= 1
    out = tmp_path / "child.txt"
    pid = os.fork()
    if pid == 0:                                      # the copy, like RQ's work horse
        try:
            out.write_text(str(engine.pool.checkedin()))
        finally:
            os._exit(0)
    os.waitpid(pid, 0)
    assert out.read_text() == "0"                     # the copy started with an empty pool
    assert engine.pool.checkedin() == parent_conn     # and the parent's connections are untouched


def test_failed_job_records_the_error(api, business_id, monkeypatch):
    from src.api import service

    def broken(*a, **k):
        raise RuntimeError("model data missing")
    monkeypatch.setattr(service, "build_world", broken)
    sim = api.post(f"/api/v1/businesses/{business_id}/simulations", json=FAST).json()
    sim = api.get(sim["links"]["self"]).json()
    assert sim["status"] == "failed" and "model data missing" in sim["error"]
    assert "model data missing" in api.get(sim["links"]["report"]).json()["detail"]


def test_first_impressions_job_then_both_versions(api, business_id, monkeypatch):
    from src.api import jobs

    class Model:                       # picks the new place only when it carries its real name
        name = "fake"

        def chat(self, system, user, seed=0):
            for line in user.splitlines():
                if line[:2] in ("A.", "B.", "C.", "D.") and '"Slice of Heaven"' in line:
                    return json.dumps({"choice": line[0], "reason": "Looks good."})
            return json.dumps({"choice": "A", "reason": "My usual.", "quote": "I stick with my usual place."})
    monkeypatch.setattr(jobs, "make_client", lambda cfg: Model())
    r = api.post(f"/api/v1/businesses/{business_id}/impressions", json={"sample": 6, "quotes": False})
    assert r.status_code == 202
    run = api.get(f"/api/v1/impressions/{r.json()['id']}").json()
    assert run["status"] == "finished" and run["summary"]["agents"] == 6 and run["model"] == "fake"
    assert run["summary"]["concept_appeal"] > 0
    sim = api.post(f"/api/v1/businesses/{business_id}/simulations", json=FAST).json()
    assert sim["impression_run_id"] == run["id"]
    report = api.get(sim["links"]["report"]).json()
    assert set(report["scenarios"]) == {"rules only", "with first impressions"}
    no_imp = api.post(f"/api/v1/businesses/{business_id}/simulations",
                      json={**FAST, "use_first_impressions": False}).json()
    assert no_imp["impression_run_id"] is None


def test_agent_with_persona(api):
    a = api.get("/api/v1/agents/13").json()
    assert a["attributes"]["first_name"] and a["persona"]["first_name"] == a["attributes"]["first_name"]
    assert api.get("/api/v1/agents/99999").status_code == 404


def test_migrations_build_the_same_tables(tmp_path):
    """alembic upgrade head on an empty database gives exactly the tables, columns, indexes and
    foreign keys the models define."""
    from alembic import command
    from alembic.autogenerate import compare_metadata
    from alembic.config import Config
    from alembic.migration import MigrationContext
    from sqlalchemy import create_engine, inspect
    from src.api.models import Base
    url = f"sqlite:///{tmp_path}/migrated.db"
    before = os.environ.get("BIZSIM_DATABASE_URL")
    os.environ["BIZSIM_DATABASE_URL"] = url
    from src.api import settings
    settings.get_settings.cache_clear()
    try:
        command.upgrade(Config("alembic.ini"), "head")
        engine = create_engine(url)
        assert set(inspect(engine).get_table_names()) - {"alembic_version"} == set(Base.metadata.tables)
        with engine.connect() as conn:
            diff = compare_metadata(MigrationContext.configure(conn), Base.metadata)
        assert diff == [], diff
        command.downgrade(Config("alembic.ini"), "0001")          # and the accounts migration can be undone
        assert "users" not in inspect(create_engine(url)).get_table_names()
    finally:
        if before is None:
            os.environ.pop("BIZSIM_DATABASE_URL", None)
        else:
            os.environ["BIZSIM_DATABASE_URL"] = before
        settings.get_settings.cache_clear()


def test_owner_area_numbers(api):
    """Owners can give their own population and competitor count; otherwise a typical area is used,
    and the world preview and assumptions say which."""
    spec = dict(PIZZA, name="Regional Slice", location="rest_of_nsw")
    typical = api.post("/api/v1/businesses", json=spec).json()["id"]
    w = api.get(f"/api/v1/businesses/{typical}/world").json()
    assert w["catchment_adults"] == 6 * 825 == 4950 and len(w["competitors"]) == 5
    assert not w["catchment_from_owner"] and not w["competitors_from_owner"]
    options = api.get("/api/v1/options").json()["typical_area"]["rest_of_nsw"]["takeaway"]
    assert options == {"competitors": 5, "adults_per_outlet": 825, "adults": 4950}

    mine = api.post("/api/v1/businesses", json=dict(spec, catchment_adults=12000, competitors_nearby=2)).json()["id"]
    w = api.get(f"/api/v1/businesses/{mine}/world").json()
    assert w["catchment_adults"] == 12000 and len(w["competitors"]) == 2
    assert w["catchment_from_owner"] and w["competitors_from_owner"]

    only_rivals = api.post("/api/v1/businesses", json=dict(spec, competitors_nearby=0)).json()["id"]
    assert api.get(f"/api/v1/businesses/{only_rivals}/world").json()["catchment_adults"] == 825   # the only takeaway

    sim = api.post(f"/api/v1/businesses/{mine}/simulations", json=FAST).json()["id"]
    rows = {r["assumption"]: r for r in api.get(f"/api/v1/simulations/{sim}/report").json()["assumptions"]}
    assert rows["Adults within reach (the catchment)"]["value"] == "12,000"
    assert rows["Adults within reach (the catchment)"]["basis"] == "your input"
    assert rows["Nearby competitors"]["basis"] == "your input"
    sim2 = api.post(f"/api/v1/businesses/{typical}/simulations", json=FAST).json()["id"]
    rows = {r["assumption"]: r for r in api.get(f"/api/v1/simulations/{sim2}/report").json()["assumptions"]}
    assert "not a count of a real place" in rows["Adults within reach (the catchment)"]["source"]

    bad = api.post("/api/v1/businesses", json=dict(spec, catchment_adults=50, competitors_nearby=2.5))
    assert bad.status_code == 422
    assert any("catchment_adults" in p for p in bad.json()["problems"])
    assert any("competitors_nearby" in p for p in bad.json()["problems"])


def test_real_suburbs(api):
    """A business can draw on real suburbs: Census population, reweighted residents, estimated competitors."""
    found = api.get("/api/v1/suburbs", params={"q": "hurst"}).json()
    assert found[0]["name"] == "Hurstville" and found[0]["code"] == "SAL11971" and found[0]["adults"] == 27099
    assert all("hurst" in s["name"].lower() for s in found)
    assert api.get("/api/v1/suburbs", params={"q": "h"}).json() == []           # too short to search
    assert [s["name"] for s in api.get("/api/v1/suburbs", params={"codes": "SAL13197,SAL11971"}).json()] == ["Penshurst", "Hurstville"]

    spec = dict(PIZZA, name="Hurstville Slice", suburbs=["SAL11971", "SAL13197"])
    biz = api.post("/api/v1/businesses", json=spec).json()["id"]
    w = api.get(f"/api/v1/businesses/{biz}/world").json()
    assert w["area"]["adults"] == 27099 + 10665 == w["catchment_adults"]
    assert [s["name"] for s in w["area"]["suburbs"]] == ["Hurstville", "Penshurst"]
    assert w["area"]["quality"] in ("good", "fair") and w["competitors_estimated"]
    assert len(w["competitors"]) == round(37764 / 825) - 1                      # NSW average density

    sim = api.post(f"/api/v1/businesses/{biz}/simulations", json=FAST).json()["id"]
    rows = {r["assumption"]: r for r in api.get(f"/api/v1/simulations/{sim}/report").json()["assumptions"]}
    assert rows["Adults within reach (the catchment)"]["basis"] == "census"
    assert "Hurstville, Penshurst" in rows["Adults within reach (the catchment)"]["source"]
    assert rows["Nearby competitors"]["basis"] == "estimate"
    assert "Residents matched to your suburbs" in rows
    people = api.get(f"/api/v1/simulations/{sim}/people").json()
    assert len(people["people"]) > 1288                    # residents from all of NSW, reweighted
    assert len({p["weight"] for p in people["people"]}) > 10
    assert abs(sum(people["real_people"].values()) - 37764) < 100

    bad = api.post("/api/v1/businesses", json=dict(spec, suburbs=["SAL99999"])).json()
    assert any("suburbs" in p for p in bad["problems"])
    unknown = api.post("/api/v1/businesses", json=dict(spec, suburbs=["SAL19999"]))
    assert unknown.status_code == 422 and "no NSW suburb" in str(unknown.json())

    # suburbs belong to Greater Sydney or the rest of NSW, and must match the business's location
    assert found[0]["region"] == "greater_sydney"
    sydney = api.get("/api/v1/suburbs", params={"region": "greater_sydney"}).json()
    assert len(sydney) == 12 and all(s["region"] == "greater_sydney" for s in sydney)
    assert [s["adults"] for s in sydney] == sorted((s["adults"] for s in sydney), reverse=True)   # biggest first
    regional = api.get("/api/v1/suburbs", params={"q": "wollong", "region": "rest_of_nsw"}).json()
    assert regional[0]["name"] == "Wollongong"
    assert api.get("/api/v1/suburbs", params={"q": "hurstville", "region": "rest_of_nsw"}).json() == []
    assert api.get("/api/v1/suburbs", params={"region": "mars"}).status_code == 422
    mixed = api.post("/api/v1/businesses", json=dict(spec, location="rest_of_nsw"))
    assert mixed.status_code == 422
    assert "Hurstville, Penshurst are in Greater Sydney, but the location is regional NSW" in str(mixed.json())
