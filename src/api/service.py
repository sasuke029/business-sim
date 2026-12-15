"""Shared, read-only resources and helpers used by the API and the worker."""
import hashlib
import json
from datetime import date
from functools import lru_cache

import pandas as pd
import yaml

from src.engine.impressions import load_cards
from src.world.business import Business
from src.world.world import World, load_config

from .settings import get_settings


@lru_cache
def world_config() -> dict:
    return load_config(get_settings().world_config)


@lru_cache
def engine_config() -> dict:
    with open(get_settings().engine_config, encoding="utf-8") as f:
        return yaml.safe_load(f)


@lru_cache
def agents() -> pd.DataFrame:
    return pd.read_csv(get_settings().agents_path, keep_default_na=False)


@lru_cache
def cards() -> dict:
    return load_cards(get_settings().cards_path)


def validate_business(spec: dict) -> Business:
    """Raises src.world.business.BusinessError listing every problem."""
    b = Business.from_dict(spec, world_config())
    if b.suburbs:
        from src.world.world import check_suburbs
        check_suburbs(b, suburbs())
    return b


def spec_hash(spec: dict) -> str:
    return hashlib.sha256(json.dumps(spec, sort_keys=True, default=str).encode()).hexdigest()


def build_world(spec: dict, start: date | None = None, weeks: int | None = None) -> World:
    return World.build(validate_business(spec), agents(), world_config(), start=start, weeks=weeks)


@lru_cache
def suburbs():
    """NSW suburbs with their 2021 Census populations (data/processed/suburbs)."""
    from src.population import reweight
    return reweight.load(world_config().get("suburbs_dir", "data/processed/suburbs"))[0]
