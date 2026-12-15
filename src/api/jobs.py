"""Background jobs, run by the worker.

run_simulation(simulation_id)   build the report for a business and store it
run_impressions(run_id)         first impressions and why-not quotes from the language model

Both update status, progress and message in the database as they go, record
the error if they fail, and never leave a job stuck in "running".
"""
import logging
import tempfile
import time
from datetime import date, timedelta

import pandas as pd
from sqlalchemy import insert, update

from src.engine.impressions import collect, summarise
from src.engine.quotes import collect_quotes
from src.engine.report import PRICE_POINTS, build_report
from src.engine.simulate import simulate
from src.personas.llm import make_client

from . import service
from .db import session_factory
from .models import Decision, ImpressionRun, Simulation, now
from .settings import get_settings

log = logging.getLogger("bizsim.jobs")


class _Progress:
    """Writes progress to the job's row at most once a second."""

    def __init__(self, Session, model, job_id):
        self.Session, self.model, self.job_id, self.last = Session, model, job_id, 0.0

    def __call__(self, message, done, total, force=False):
        t = time.monotonic()
        if not force and t - self.last < 1.0:
            return
        self.last = t
        with self.Session() as s:
            job = s.get(self.model, self.job_id)
            job.message, job.progress = message[:200], round(done / max(total, 1), 3)
            s.commit()


def _start(Session, model, job_id):
    with Session() as s:
        job = s.get(model, job_id)
        if job is None:
            raise LookupError(f"{model.__tablename__} {job_id} not found")
        job.status, job.started_at, job.message = "running", now(), "starting"
        s.commit()
        return job.params, job.business_id


def _fail(Session, model, job_id, exc):
    log.exception("%s %s failed", model.__tablename__, job_id)
    with Session() as s:
        job = s.get(model, job_id)
        if job is not None:
            job.status, job.finished_at = "failed", now()
            job.error = f"{type(exc).__name__}: {exc}"
            job.message = "failed"
            s.commit()


ABANDONED = "The worker stopped before finishing this (it may have been restarted). Start it again."


def fail_abandoned(session) -> int:
    """Jobs still marked running well after the worker's time limit were never going to finish:
    the worker was stopped (restarted, out of memory) part way. Mark them failed so the app
    stops showing progress for them. Returns how many were marked."""
    cutoff = now() - timedelta(seconds=get_settings().job_timeout_seconds + 120)
    marked = 0
    for model in (Simulation, ImpressionRun):
        result = session.execute(update(model)
                                 .where(model.status == "running", model.started_at.is_not(None),
                                        model.started_at < cutoff)
                                 .values(status="failed", message="failed", error=ABANDONED, finished_at=now()))
        marked += result.rowcount or 0
    if marked:
        session.commit()
        log.warning("marked %d abandoned job(s) as failed", marked)
    return marked


def latest_impressions(session, business_id):
    """The most recent finished first-impressions run for a business, or None."""
    from sqlalchemy import select
    return session.scalars(select(ImpressionRun)
                           .where(ImpressionRun.business_id == business_id, ImpressionRun.status == "finished")
                           .order_by(ImpressionRun.finished_at.desc()).limit(1)).first()


# ---------------------------------------------------------------------------- simulation
def run_simulation(simulation_id):
    Session = session_factory()
    try:
        params, business_id = _start(Session, Simulation, simulation_id)
        with Session() as s:
            sim = s.get(Simulation, simulation_id)
            spec = sim.business.spec
            imp = s.get(ImpressionRun, sim.impression_run_id) if sim.impression_run_id else None
            impressions, quotes = (imp.summary, imp.quotes or {}) if imp else (None, {})
        start = date.fromisoformat(params["start_date"]) if params.get("start_date") else None
        world = service.build_world(spec, start=start, weeks=params.get("weeks"))
        ecfg = service.engine_config()
        progress = _Progress(Session, Simulation, simulation_id)
        report = build_report(world, ecfg, impressions, quotes, runs=params["runs"],
                              price_points=PRICE_POINTS if params.get("price_response", True) else None,
                              progress=progress)
        progress("saving decisions", 1, 1, force=True)
        _save_decisions(Session, simulation_id, world, ecfg, impressions)
        with Session() as s:
            sim = s.get(Simulation, simulation_id)
            sim.report, sim.status, sim.progress = report, "finished", 1.0
            sim.message, sim.finished_at = "finished", now()
            s.commit()
        log.info("simulation %s finished", simulation_id)
    except Exception as exc:                                  # noqa: BLE001 - recorded on the job
        _fail(Session, Simulation, simulation_id, exc)
        raise


def _save_decisions(Session, simulation_id, world, ecfg, impressions):
    """Every decision of the first run (seed 0) of each version."""
    versions = {"rules only": 0.0}
    if impressions:
        versions["with first impressions"] = impressions["concept_appeal"]
    with Session() as s:
        for label, appeal in versions.items():
            d = simulate(world, {**ecfg, "concept_appeal": appeal}, seed=0).decisions
            rows = d.assign(simulation_id=simulation_id, version=label).astype({"agent_id": int, "day": int,
                                                                              "chosen": int})
            records = rows[["simulation_id", "version", "day", "agent_id", "outcome", "reason", "channel",
                            "chosen"]].to_dict("records")
            for k in range(0, len(records), 5000):
                s.execute(insert(Decision), records[k:k + 5000])
        s.commit()


# ---------------------------------------------------------------------------- first impressions
def run_impressions(run_id):
    Session = session_factory()
    try:
        params, business_id = _start(Session, ImpressionRun, run_id)
        with Session() as s:
            from .models import Business
            spec = s.get(Business, business_id).spec
        world = service.build_world(spec)
        settings = get_settings()
        client = make_client({"provider": settings.llm_provider, "model": settings.llm_model,
                              "host": settings.ollama_host, "temperature": settings.llm_temperature,
                              "timeout_seconds": settings.llm_timeout_seconds})
        sample = params["sample"]
        progress = _Progress(Session, ImpressionRun, run_id)
        done = {"n": 0}

        def on_line(message):
            if message.strip().startswith("["):
                done["n"] += 1
            progress(f"asking agents: {done['n']}/{sample}", done["n"], sample + (6 if params.get("quotes") else 0))

        with tempfile.TemporaryDirectory() as tmp:
            answers = collect(world, service.cards(), client, tmp, sample=sample, seed=params.get("seed", 0),
                              log=on_line)
        summary = summarise(answers)
        quotes = {}
        if params.get("quotes", True):
            progress("writing quotes", sample, sample + 6, force=True)
            ecfg = {**service.engine_config(), "concept_appeal": summary["concept_appeal"]}
            quotes = collect_quotes(world, ecfg, service.cards(), client, per_reason=params.get("quotes_per_reason", 2),
                                    log=lambda m: None)
        with Session() as s:
            run = s.get(ImpressionRun, run_id)
            run.summary, run.quotes, run.model = summary, quotes, client.name
            run.answers = pd.DataFrame(answers).to_dict("records")
            run.status, run.progress, run.message, run.finished_at = "finished", 1.0, "finished", now()
            s.commit()
        log.info("first impressions %s finished", run_id)
    except Exception as exc:                                  # noqa: BLE001
        _fail(Session, ImpressionRun, run_id, exc)
        raise
