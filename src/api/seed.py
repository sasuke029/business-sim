"""Load the 2,000 agents and their persona cards into the database.

Usage: python -m src.api.seed [--force]
Runs on container start; does nothing if the agents are already there
(--force replaces them, for example after rebuilding the population).
"""
import argparse
import logging

from sqlalchemy import delete, func, insert, select

from . import service
from .db import session_factory
from .models import Agent

log = logging.getLogger("bizsim.seed")


def seed(force: bool = False) -> int:
    with session_factory()() as s:
        count = s.scalar(select(func.count()).select_from(Agent))
        if count and not force:
            log.info("agents already loaded (%d)", count)
            return 0
        if count:
            s.execute(delete(Agent))
        cards = service.cards()
        rows = [{"agent_id": int(r["agent_id"]), "location": r["location"], "age": r["age"], "sex": r["sex"],
                 "attributes": r, "persona": cards.get(int(r["agent_id"]))}
                for r in service.agents().to_dict("records")]
        for k in range(0, len(rows), 500):
            s.execute(insert(Agent), rows[k:k + 500])
        s.commit()
        log.info("loaded %d agents (%d with persona cards)", len(rows), sum(r["persona"] is not None for r in rows))
        return len(rows)


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    p = argparse.ArgumentParser(description="Load agents into the database")
    p.add_argument("--force", action="store_true")
    seed(p.parse_args().force)


if __name__ == "__main__":
    main()
