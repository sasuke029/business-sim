"""The simulation calendar: one row per day, with NSW public holidays and how
busy each category is that day."""
from datetime import date, timedelta

import holidays
import pandas as pd

from .hours import DAYS


def next_monday(today: date = None) -> date:
    today = today or date.today()
    return today + timedelta(days=(7 - today.weekday()) % 7 or 7)


def build_calendar(start: date, weeks: int, cfg: dict) -> pd.DataFrame:
    """Columns: date, week (1..), day (mon..sun), public_holiday (name or ''),
    day_type (the day, or 'public_holiday'), and demand_<category> (relative
    demand that day; Monday to Sunday of a normal week average 1)."""
    days = [start + timedelta(days=i) for i in range(weeks * 7)]
    nsw = holidays.AU(subdiv="NSW", years=sorted({d.year for d in days}))
    cal = pd.DataFrame({"date": days})
    cal["week"] = [i // 7 + 1 for i in range(len(days))]
    cal["day"] = [DAYS[d.weekday()] for d in days]
    cal["public_holiday"] = [nsw.get(d, "") for d in days]
    cal["day_type"] = cal["day"].where(cal["public_holiday"] == "", "public_holiday")
    for category, factors in cfg["day_factor"].items():
        week_mean = sum(factors[d] for d in DAYS) / 7
        cal[f"demand_{category}"] = cal["day_type"].map(factors) / week_mean
    return cal
