"""Phase 2: write a persona card for each agent.

Usage (from the project root, with Ollama running):
    python -m src.personas.generate --limit 20        # try a few first
    python -m src.personas.generate                   # all agents (resumes where it stopped)

Reads   data/processed/agents.csv, config/personas.yaml
Writes  data/processed/personas.jsonl   one line per agent, appended as it goes

The run can be stopped at any time with Ctrl+C. Running it again skips agents
that already have a card, so nothing is generated twice.
"""
import argparse
import json
import time
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import yaml

from .llm import make_client
from .prompt import SYSTEM, add_spending_levels, parse_json, persona_prompt, validate_persona


def repair_tail(path: Path) -> bool:
    """If the last card was cut off mid-write (power loss, shutdown), remove that half line
    so the file can be read and appended to again. Returns True if something was removed."""
    path = Path(path)
    if not path.exists() or path.stat().st_size == 0:
        return False
    data = path.read_bytes()
    if data.endswith(b"\n"):
        return False
    path.write_bytes(data[:data.rfind(b"\n") + 1])
    return True


def load_done(path: Path) -> set:
    if not path.exists():
        return set()
    with open(path, encoding="utf-8") as f:
        return {json.loads(line)["agent_id"] for line in f if line.strip()}


def drop_failing(path: Path, agents: pd.DataFrame, log=print) -> list:
    """Remove cards that break the current rule checks, so the next run writes them again.
    Use after the checks get stricter. The removed cards are kept in <file>.dropped.jsonl."""
    from .prompt import check_facts
    path = Path(path)
    rows = agents.set_index("agent_id")
    keep, dropped = [], []
    with open(path, encoding="utf-8") as f:
        lines = [l for l in f if l.strip()]
    for line in lines:
        r = json.loads(line)
        agent = next(rows.loc[[r["agent_id"]]].reset_index().itertuples(index=False))
        problems = check_facts(r["persona"], agent)
        (dropped if problems else keep).append(line)
        if problems:
            log(f"  drop agent {r['agent_id']} ({r['persona']['first_name']}): {'; '.join(problems)}")
    if dropped:
        with open(path.with_suffix(".dropped.jsonl"), "a", encoding="utf-8") as f:
            f.writelines(dropped)
        with open(path, "w", encoding="utf-8") as f:
            f.writelines(keep)
    log(f"Kept {len(keep)} cards, dropped {len(dropped)}")
    return dropped


def generate_one(client, agent, max_retries=3) -> dict:
    last = None
    for attempt in range(max_retries):
        try:
            reply = client.chat(SYSTEM, persona_prompt(agent), seed=int(agent.agent_id) * 10 + attempt)
            return validate_persona(parse_json(reply), agent)
        except (ValueError, KeyError) as e:     # bad JSON or bad content: ask again
            last = e
    raise ValueError(f"agent {agent.agent_id}: no valid persona after {max_retries} tries ({last})")


def run(client, agents: pd.DataFrame, out_path, limit=None, max_retries=3, log=print) -> dict:
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    if repair_tail(out_path):
        log("Removed a half-written card at the end of the file (it will be written again)")
    done = load_done(out_path)
    todo = agents[~agents["agent_id"].isin(done)]
    if limit:
        todo = todo.head(limit)
    log(f"{len(done)} agents already have a card; generating {len(todo)} with {client.name}")
    stats = {"written": 0, "failed": [], "seconds": 0.0}
    start = time.time()
    with open(out_path, "a", encoding="utf-8") as f:
        for i, agent in enumerate(todo.itertuples(index=False), 1):
            try:
                card = generate_one(client, agent, max_retries)
            except ValueError as e:
                stats["failed"].append(int(agent.agent_id))
                log(f"  skipped: {e}")
                continue
            f.write(json.dumps({"agent_id": int(agent.agent_id), "model": client.name,
                                "created": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                                "persona": card}, ensure_ascii=False) + "\n")
            f.flush()
            stats["written"] += 1
            elapsed = time.time() - start
            log(f"  [{i}/{len(todo)}] agent {agent.agent_id}: {card['first_name']}, {card['occupation']} "
                f"({elapsed / i:.1f}s each)")
    stats["seconds"] = round(time.time() - start, 1)
    return stats


def main():
    p = argparse.ArgumentParser(description="Generate persona cards")
    p.add_argument("--config", default="config/personas.yaml")
    p.add_argument("--agents", default="data/processed/agents.csv")
    p.add_argument("--out", default="data/processed/personas.jsonl")
    p.add_argument("--limit", type=int, help="only this many new agents")
    p.add_argument("--model", help="override the model in the config")
    p.add_argument("--drop-failing", action="store_true",
                   help="remove existing cards that fail the current checks, then stop")
    a = p.parse_args()
    if a.drop_failing:
        drop_failing(Path(a.out), pd.read_csv(a.agents))
        return
    cfg = yaml.safe_load(open(a.config))
    client = make_client(cfg, a.model)
    agents = add_spending_levels(pd.read_csv(a.agents))
    stats = run(client, agents, a.out, a.limit, cfg.get("max_retries", 3))
    print(f"Done: {stats['written']} written, {len(stats['failed'])} failed, {stats['seconds']}s")
    if stats["failed"]:
        print(f"Failed agent ids (run again to retry): {stats['failed']}")


if __name__ == "__main__":
    main()
