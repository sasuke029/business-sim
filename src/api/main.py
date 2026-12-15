"""The business-sim API.

Run locally:   uvicorn src.api.main:app --reload
In Docker:     docker compose up        (see README)
Docs:          http://localhost:8000/docs
"""
import logging
import uuid
from pathlib import Path

import pandas as pd
import yaml
from fastapi import APIRouter, Depends, FastAPI, HTTPException, Query, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from src.population.schema import categories
from src.world.business import CHANNELS, CUISINES, FEATURES, QUALITY, BusinessError
from src.world.competitors import competitor_table, typical_count

from . import admin, auth, jobs, queue, service
from .auth import Problem, active_user, check_limit, csrf_check, verified_user
from .db import get_engine, get_session
from .models import Agent, Business, Decision, ImpressionRun, Simulation, User
from .schemas import (AgentOut, BusinessIn, BusinessOut, DecisionOut, ImpressionsIn, ImpressionsOut, OwnerOut, Page,
                      PeopleOut, Person, SimulationIn, SimulationOut, SuburbOut)
from .settings import get_settings

VERSION = "1.1.0"
log = logging.getLogger("bizsim.api")

# Every endpoint here needs a logged-in user (and admins need two-factor on).
router = APIRouter(prefix="/api/v1", dependencies=[Depends(active_user)])


def _get(session: Session, model, id_, name: str, user: User):
    """The row if it exists and belongs to the user (admins can see everything). Someone else's
    business answers 404, the same as one that doesn't exist, so ids can't be probed."""
    obj = session.get(model, id_)
    business = obj if isinstance(obj, Business) else getattr(obj, "business", None) if obj else None
    if obj is not None and business is None and hasattr(obj, "business_id"):
        business = session.get(Business, obj.business_id)
    if obj is None or (not user.is_admin and (business is None or business.owner_id != user.id)):
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"{name} {id_} not found")
    return obj


def _business_out(b: Business, viewer: User | None = None) -> BusinessOut:
    summary = service.validate_business(b.spec).summary(service.world_config())
    owner = (OwnerOut(id=b.owner.id, name=b.owner.name, email=b.owner.email)
             if viewer is not None and viewer.is_admin and b.owner is not None else None)
    return BusinessOut(id=b.id, name=b.name, spec=b.spec, summary=summary, created_at=b.created_at, owner=owner)


def _job_fields(job) -> dict:
    return dict(id=job.id, business_id=job.business_id, status=job.status, progress=job.progress,
                message=job.message, error=job.error, params=job.params, created_at=job.created_at,
                started_at=job.started_at, finished_at=job.finished_at)


def _simulation_out(sim: Simulation) -> SimulationOut:
    base = f"/api/v1/simulations/{sim.id}"
    return SimulationOut(**_job_fields(sim), impression_run_id=sim.impression_run_id,
                         links={"self": base, "report": f"{base}/report", "decisions": f"{base}/decisions"})


def _impressions_out(run: ImpressionRun) -> ImpressionsOut:
    return ImpressionsOut(**_job_fields(run), model=run.model, summary=run.summary, quotes=run.quotes)


# ---------------------------------------------------------------------------- reference data
@router.get("/options", summary="Choices for the business form")
def options():
    cfg = service.world_config()
    examples = {}
    for path in sorted(Path("config/businesses").glob("*.yaml")):
        examples[path.stem] = yaml.safe_load(path.read_text(encoding="utf-8"))
    return {"categories": {k: {"reference_spend_per_person": v["reference_spend_per_person"]}
                           for k, v in cfg["categories"].items()},
            "locations": categories("location"), "cuisines": CUISINES, "features": FEATURES, "channels": CHANNELS,
            "quality": list(QUALITY), "price_levels": cfg["price_levels"],
            # what is used when the owner doesn't give their own area numbers
            "typical_area": {loc: {cat: {"competitors": typical_count(loc, cat, cfg),
                                         "adults_per_outlet": cfg["categories"][cat]["adults_per_outlet"],
                                         "adults": (typical_count(loc, cat, cfg) + 1) * cfg["categories"][cat]["adults_per_outlet"]}
                                   for cat in cfg["categories"]}
                             for loc in categories("location")},
            "limits": {"max_runs": get_settings().max_runs, "max_weeks": get_settings().max_weeks},
            "examples": examples}


# ---------------------------------------------------------------------------- businesses
@router.post("/businesses", status_code=201, response_model=BusinessOut, summary="Check and save a business")
def create_business(body: BusinessIn, user: User = Depends(verified_user), session: Session = Depends(get_session)):
    spec = body.model_dump(exclude_unset=True)
    b = service.validate_business(spec)                    # raises BusinessError -> 422 with every problem
    row = Business(name=b.name, spec=spec, spec_hash=service.spec_hash(spec), owner_id=user.id)
    session.add(row)
    session.commit()
    return _business_out(row, user)


@router.get("/businesses", response_model=Page[BusinessOut])
def list_businesses(limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0),
                    scope: str = Query("mine", pattern="^(mine|all)$", description="all: everyone's (admins only)"),
                    user: User = Depends(active_user), session: Session = Depends(get_session)):
    q = select(Business)
    if scope == "mine" or not user.is_admin:
        q = q.where(Business.owner_id == user.id)
    total = session.scalar(select(func.count()).select_from(q.subquery()))
    rows = session.scalars(q.order_by(Business.created_at.desc()).limit(limit).offset(offset)).all()
    return Page(total=total, limit=limit, offset=offset, items=[_business_out(b, user) for b in rows])


@router.get("/businesses/{business_id}", response_model=BusinessOut)
def get_business(business_id: uuid.UUID, user: User = Depends(active_user), session: Session = Depends(get_session)):
    return _business_out(_get(session, Business, business_id, "business", user), user)


@router.get("/businesses/{business_id}/world", summary="Competitors, calendar and market size (fast, no simulation)")
def get_world(business_id: uuid.UUID, user: User = Depends(active_user), session: Session = Depends(get_session)):
    b = _get(session, Business, business_id, "business", user)
    world = service.build_world(b.spec)
    b_obj = world.business
    cal = world.calendar
    return {"competitors": competitor_table(world.competitors).to_dict("records"),
            "calendar": {"start": cal["date"].iloc[0].isoformat(), "end": cal["date"].iloc[-1].isoformat(),
                         "weeks": int(cal["week"].max()),
                         "public_holidays": [{"date": d.isoformat(), "name": n} for d, n in
                                             cal.loc[cal["public_holiday"] != "", ["date", "public_holiday"]].values]},
            "market": world.market_summary(),
            "catchment_adults": int(world.catchment_adults()),
            "area": None if world.area is None else {
                "suburbs": [{"code": c, "name": n} for c, n in zip(world.area.codes, world.area.names)],
                "adults": world.area.adults, "effective_residents": world.area.effective_residents,
                "quality": world.area.quality, "skipped": world.area.skipped},
            "competitors_estimated": world.area is not None and b_obj.competitors_nearby is None,
            "catchment_from_owner": b_obj.catchment_adults is not None,
            "competitors_from_owner": b_obj.competitors_nearby is not None,
            "adults_per_outlet": int(world.category["adults_per_outlet"]),
            "people_per_agent": float(world.people_per_agent()),
            "price_level": b_obj.price_level(world.cfg),
            "fair_share_weekly_sales": float(world.fair_share_baseline().groupby("week")["fair_share_sales"].sum().median()),
            "break_even_weekly_sales": (b_obj.break_even_weekly_sales(world.cfg) if b_obj.fixed_costs_weekly else None)}


# ---------------------------------------------------------------------------- simulations
@router.post("/businesses/{business_id}/simulations", status_code=202, response_model=SimulationOut,
             summary="Start a simulation (runs in the background)")
def start_simulation(business_id: uuid.UUID, body: SimulationIn, user: User = Depends(verified_user),
                     session: Session = Depends(get_session)):
    b = _get(session, Business, business_id, "business", user)
    s = get_settings()
    problems = []
    if body.runs > s.max_runs:
        problems.append(f"runs can be at most {s.max_runs}")
    if body.weeks and body.weeks > s.max_weeks:
        problems.append(f"weeks can be at most {s.max_weeks}")
    if problems:
        return JSONResponse(status_code=422, content={"detail": "invalid simulation settings", "problems": problems})
    check_limit(session, user, "simulations")
    imp = jobs.latest_impressions(session, b.id) if body.use_first_impressions else None
    sim = Simulation(business_id=b.id, params=body.model_dump(mode="json"), impression_run_id=imp.id if imp else None,
                     created_by=user.id)
    session.add(sim)
    session.commit()
    queue.enqueue(jobs.run_simulation, sim.id)
    session.refresh(sim)
    return _simulation_out(sim)


@router.get("/businesses/{business_id}/simulations", response_model=Page[SimulationOut])
def list_simulations(business_id: uuid.UUID, limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0),
                     user: User = Depends(active_user), session: Session = Depends(get_session)):
    _get(session, Business, business_id, "business", user)
    jobs.fail_abandoned(session)
    q = select(Simulation).where(Simulation.business_id == business_id)
    total = session.scalar(select(func.count()).select_from(q.subquery()))
    rows = session.scalars(q.order_by(Simulation.created_at.desc()).limit(limit).offset(offset)).all()
    return Page(total=total, limit=limit, offset=offset, items=[_simulation_out(x) for x in rows])


@router.get("/simulations/{simulation_id}", response_model=SimulationOut, summary="Status and progress")
def get_simulation(simulation_id: uuid.UUID, user: User = Depends(active_user), session: Session = Depends(get_session)):
    jobs.fail_abandoned(session)
    return _simulation_out(_get(session, Simulation, simulation_id, "simulation", user))


@router.get("/simulations/{simulation_id}/report", summary="The full results (when finished)")
def get_report(simulation_id: uuid.UUID, user: User = Depends(active_user), session: Session = Depends(get_session)):
    sim = _get(session, Simulation, simulation_id, "simulation", user)
    if sim.status != "finished":
        detail = f"simulation is {sim.status}" + (f" ({sim.progress:.0%})" if sim.status == "running" else "")
        if sim.error:
            detail += f": {sim.error}"
        return JSONResponse(status_code=409, content={"detail": detail, "status": sim.status})
    return sim.report


@router.get("/simulations/{simulation_id}/decisions", response_model=Page[DecisionOut],
            summary="Every decision of the first run, with its reason")
def get_decisions(simulation_id: uuid.UUID, version: str | None = None, outcome: str | None = None,
                  reason: str | None = None, agent_id: int | None = None,
                  limit: int = Query(100, ge=1, le=1000), offset: int = Query(0, ge=0),
                  user: User = Depends(active_user), session: Session = Depends(get_session)):
    _get(session, Simulation, simulation_id, "simulation", user)
    q = select(Decision).where(Decision.simulation_id == simulation_id)
    for col, value in ((Decision.version, version), (Decision.outcome, outcome), (Decision.reason, reason),
                       (Decision.agent_id, agent_id)):
        if value is not None:
            q = q.where(col == value)
    total = session.scalar(select(func.count()).select_from(q.subquery()))
    rows = session.scalars(q.order_by(Decision.id).limit(limit).offset(offset)).all()
    return Page(total=total, limit=limit, offset=offset, items=[DecisionOut.model_validate(r) for r in rows])


@router.get("/simulations/{simulation_id}/people", response_model=PeopleOut,
            summary="What each local person did in the first run")
def get_people(simulation_id: uuid.UUID, version: str | None = None, user: User = Depends(active_user),
               session: Session = Depends(get_session)):
    """status per person: bought; went_elsewhere (knew of it, chose another place); never_heard (wanted this
    kind of food but had not heard of the business); no_need (did not want this kind of food in the period)."""
    sim = _get(session, Simulation, simulation_id, "simulation", user)
    if sim.status != "finished":
        return JSONResponse(status_code=409, content={"detail": f"simulation is {sim.status}", "status": sim.status})
    versions = session.scalars(select(Decision.version).where(Decision.simulation_id == simulation_id)
                               .distinct()).all()
    if not versions:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "no decisions stored for this simulation")
    if version is None:
        version = "with first impressions" if "with first impressions" in versions else versions[0]
    elif version not in versions:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"version '{version}' not in {sorted(versions)}")
    rows = session.execute(select(Decision.agent_id, Decision.outcome, Decision.reason)
                           .where(Decision.simulation_id == simulation_id, Decision.version == version)).all()
    visits, knew, asked = {}, set(), set()
    for agent_id, outcome, reason in rows:
        asked.add(agent_id)
        if outcome == "visited":
            visits[agent_id] = visits.get(agent_id, 0) + 1
        elif outcome == "went_elsewhere" and reason != "not_aware":
            knew.add(agent_id)
    # the residents in this business's world (reweighted when it uses real suburbs)
    world = service.build_world(sim.business.spec, weeks=1)
    weights = dict(zip(world.agents["agent_id"].astype(int), world.agents["weight"].astype(float)))
    per = world.people_per_agent()
    people = []
    for a in session.scalars(select(Agent).where(Agent.agent_id.in_(list(weights))).order_by(Agent.agent_id)):
        n = visits.get(a.agent_id, 0)
        state = ("bought" if n else "went_elsewhere" if a.agent_id in knew
                 else "never_heard" if a.agent_id in asked else "no_need")
        people.append(Person(agent_id=a.agent_id, first_name=str(a.attributes.get("first_name", "")),
                             age=a.age, sex=a.sex, status=state, visits=n, weight=round(weights[a.agent_id], 3)))
    keys = ("bought", "went_elsewhere", "never_heard", "no_need")
    counts = {k: sum(p.status == k for p in people) for k in keys}
    real = {k: int(round(sum(p.weight for p in people if p.status == k) * per, -1)) for k in keys}
    return PeopleOut(version=version, counts=counts, real_people=real, people=people)


@router.get("/suburbs", response_model=list[SuburbOut], summary="Search NSW suburbs by name (2021 Census)")
def search_suburbs(q: str = Query("", max_length=60), codes: str | None = Query(None, max_length=400,
                   description="comma-separated codes to look up instead of searching"),
                   region: str | None = Query(None, description="only suburbs in this location "
                                              "(greater_sydney or rest_of_nsw); with no q, the biggest ones"),
                   limit: int = Query(12, ge=1, le=50)):
    suburbs = service.suburbs()
    if region is not None:
        if region not in categories("location"):
            raise HTTPException(422, f"region must be one of: {', '.join(categories('location'))}")
    if codes:
        found = suburbs.reindex([c for c in codes.split(",") if c in suburbs.index])
    else:
        pool = suburbs if region is None else suburbs[suburbs["region"] == region]
        needle = q.strip().lower()
        if len(needle) < 2:
            if region is None:
                return []
            found = pool.sort_values("adults", ascending=False).head(limit)
        else:
            names = pool["name"].str.lower()
            starts, contains = names.str.startswith(needle), names.str.contains(needle, regex=False)
            # names that start with the text first, bigger places first
            found = pd.concat([pool[starts].sort_values("adults", ascending=False),
                               pool[contains & ~starts].sort_values("adults", ascending=False)]).head(limit)
    return [SuburbOut(code=c, name=r["name"], adults=int(r["adults"]), people=int(r["people"]),
                      area_sqkm=None if pd.isna(r["area_sqkm"]) else float(r["area_sqkm"]), region=r["region"])
            for c, r in found.iterrows()]


# ---------------------------------------------------------------------------- first impressions
@router.post("/businesses/{business_id}/impressions", status_code=202, response_model=ImpressionsOut,
             summary="Ask a sample of agents for first impressions (language model, slow)")
def start_impressions(business_id: uuid.UUID, body: ImpressionsIn, user: User = Depends(verified_user),
                      session: Session = Depends(get_session)):
    b = _get(session, Business, business_id, "business", user)
    check_limit(session, user, "impressions")
    run = ImpressionRun(business_id=b.id, params=body.model_dump(), created_by=user.id)
    session.add(run)
    session.commit()
    queue.enqueue(jobs.run_impressions, run.id)
    session.refresh(run)
    return _impressions_out(run)


@router.get("/businesses/{business_id}/impressions", response_model=Page[ImpressionsOut])
def list_impressions(business_id: uuid.UUID, limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0),
                     user: User = Depends(active_user), session: Session = Depends(get_session)):
    _get(session, Business, business_id, "business", user)
    jobs.fail_abandoned(session)
    where = ImpressionRun.business_id == business_id
    total = session.scalar(select(func.count()).select_from(ImpressionRun).where(where))
    rows = session.scalars(select(ImpressionRun).where(where).order_by(ImpressionRun.created_at.desc())
                           .limit(limit).offset(offset)).all()
    return Page(total=total, limit=limit, offset=offset, items=[_impressions_out(r) for r in rows])


@router.get("/impressions/{run_id}", response_model=ImpressionsOut)
def get_impressions(run_id: uuid.UUID, user: User = Depends(active_user), session: Session = Depends(get_session)):
    jobs.fail_abandoned(session)
    return _impressions_out(_get(session, ImpressionRun, run_id, "first impressions run", user))


# ---------------------------------------------------------------------------- agents
@router.get("/agents/{agent_id}", response_model=AgentOut, summary="One synthetic person and their persona card")
def get_agent(agent_id: int, session: Session = Depends(get_session)):
    a = session.get(Agent, agent_id)
    if a is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"agent {agent_id} not found")
    return AgentOut(agent_id=a.agent_id, attributes=a.attributes, persona=a.persona)


# ---------------------------------------------------------------------------- app
def create_app() -> FastAPI:
    settings = get_settings()
    if len(settings.secret_key) < 32:
        raise RuntimeError("Set BIZSIM_SECRET_KEY to a long random value (at least 32 characters). Make one with: "
                           "python -c \"import secrets; print(secrets.token_urlsafe(48))\"")
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    app = FastAPI(title="business-sim API", version=VERSION,
                  description="Test a new business on 2,000 synthetic NSW residents. "
                              "Create a business, start a simulation, poll its status, then fetch the report. "
                              "Log in first (POST /api/v1/auth/login); requests that change something need the "
                              "X-CSRF-Token header with the value of the bizsim_csrf cookie.")
    app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_credentials=True,
                       allow_methods=["GET", "POST", "PATCH", "DELETE"], allow_headers=["Content-Type", "X-CSRF-Token"])

    @app.exception_handler(Problem)
    async def problem(request: Request, exc: Problem):
        return exc.response()

    @app.exception_handler(BusinessError)
    async def business_error(request: Request, exc: BusinessError):
        problems = [line[2:] for line in str(exc).splitlines() if line.startswith("- ")]
        return JSONResponse(status_code=422, content={"detail": "the business has problems", "problems": problems})

    @app.get("/health", summary="Database and queue reachable")
    def health():
        db_ok = True
        try:
            with get_engine().connect() as c:
                c.execute(text("select 1"))
        except Exception:                                    # noqa: BLE001
            db_ok = False
        q_ok = queue.queue_ok()
        ok = db_ok and q_ok
        return JSONResponse(status_code=200 if ok else 503,
                            content={"status": "ok" if ok else "degraded", "database": db_ok, "queue": q_ok,
                                     "version": VERSION})

    protect = [Depends(csrf_check)]
    app.include_router(auth.router, dependencies=protect)
    app.include_router(router, dependencies=protect)
    app.include_router(admin.router, dependencies=protect)
    return app


app = create_app()
