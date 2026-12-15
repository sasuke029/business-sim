"""Opening hours and when demand happens during the day."""
import re

import numpy as np

DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
_RANGE = re.compile(r"^\s*(\d{1,2}):(\d{2})\s*-\s*(\d{1,2}):(\d{2})\s*$")


def parse_range(text: str) -> tuple:
    """'16:00-22:00' -> (16.0, 22.0). A closing time at or before the opening
    time means after midnight: '17:00-01:00' -> (17.0, 25.0)."""
    m = _RANGE.match(str(text))
    if not m:
        raise ValueError(f"opening hours '{text}' should look like 16:00-22:00")
    h1, m1, h2, m2 = map(int, m.groups())
    if h1 > 23 or h2 > 24 or m1 > 59 or m2 > 59:
        raise ValueError(f"opening hours '{text}' has an impossible time")
    start, end = h1 + m1 / 60, h2 + m2 / 60
    if end <= start:
        end += 24
    return start, end


def parse_week(spec) -> dict:
    """Opening hours for each day of the week.

    spec is a string ('16:00-22:00', every day) or a dict with an optional
    'default' and per-day entries, where a day can be 'closed':
        {default: "16:00-22:00", mon: closed, fri: "16:00-23:00"}
    Returns {day: (open, close) or None}.
    """
    if isinstance(spec, str):
        spec = {"default": spec}
    if not isinstance(spec, dict):
        raise ValueError("opening_hours should be a time range or a mapping of days to time ranges")
    unknown = set(spec) - set(DAYS) - {"default"}
    if unknown:
        raise ValueError(f"opening_hours: unknown day names {sorted(unknown)} (use {DAYS})")
    week = {}
    for day in DAYS:
        value = spec.get(day, spec.get("default", "closed"))
        week[day] = None if str(value).strip().lower() == "closed" else parse_range(value)
    if all(v is None for v in week.values()):
        raise ValueError("opening_hours: closed every day")
    return week


def open_fraction(window) -> np.ndarray:
    """Share of each clock hour (0-23) that falls inside an opening window.
    Hours after midnight wrap onto the start of the same day's array, which is
    fine for weekly totals."""
    out = np.zeros(24)
    if window is None:
        return out
    start, end = window
    for h in range(int(np.floor(start)), int(np.ceil(end))):
        overlap = min(end, h + 1) - max(start, h)
        if overlap > 0:
            out[h % 24] += overlap
    return np.minimum(out, 1.0)


def hourly_demand(category: str, cfg: dict) -> np.ndarray:
    """Share of a category's daily demand in each clock hour; sums to 1."""
    out = np.zeros(24)
    for part, share in cfg["daypart_share"][category].items():
        start, end = cfg["dayparts"][part]
        out[start:end] += share / (end - start)
    return out / out.sum()


def coverage(window, category: str, cfg: dict) -> float:
    """Share of the category's daily demand that falls in the opening window."""
    return float((hourly_demand(category, cfg) * open_fraction(window)).sum())


def format_range(window) -> str:
    """(16.5, 25.0) -> '16:30-01:00'; None -> 'closed'."""
    if window is None:
        return "closed"
    def fmt(t):
        minutes = int(round(t * 60)) % (24 * 60)
        return f"{minutes // 60:02d}:{minutes % 60:02d}"
    return f"{fmt(window[0])}-{fmt(window[1])}"
