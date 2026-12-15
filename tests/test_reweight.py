"""Reweighting the 2,000 residents to real suburbs (src/population/reweight.py) and the
suburb Census file it reads (data/processed/suburbs, built by src/population/suburbs.py)."""
import numpy as np
import pandas as pd
import pytest

from src.population import reweight
from src.population.suburbs import MARGINS, agent_cells, birthplace_group


@pytest.fixture(scope="module")
def agents():
    return pd.read_csv("data/processed/agents.csv", keep_default_na=False)


@pytest.fixture(scope="module")
def data():
    return reweight.load()


def code(data, name):
    suburbs, _ = data
    return suburbs.index[suburbs["name"] == name][0]


def test_suburb_file_is_consistent(data):
    suburbs, margins = data
    assert len(suburbs) > 4000 and suburbs.index.str.match(r"SAL1\d{4}$").all()
    assert not suburbs["name"].str.contains("No usual address").any()
    assert 6_400_000 < suburbs["adults"].sum() < 6_800_000                       # NSW, aged 15+
    for m in MARGINS:                                                           # every table adds up to the adults
        cols = [c for c in margins.columns if c.startswith(m + ":")]
        total = margins[cols].sum(axis=1)
        ok = (total - suburbs["adults"]).abs() <= 0.01 * suburbs["adults"] + 2
        empty = total < 0.5 * suburbs["adults"]                                 # e.g. no private homes
        assert (ok | empty).all(), m


def test_agents_fit_the_cells(agents, data):
    """Every resident belongs to a cell that the Census tables have."""
    _, margins = data
    cells = agent_cells(agents)
    for m in MARGINS:
        known = {c.split(":", 1)[1] for c in margins.columns if c.startswith(m + ":")}
        assert set(cells[m]) <= known, m
    assert birthplace_group("australia") == "australia" and birthplace_group("china") == "east_asian"
    assert birthplace_group("other_overseas") == "other"


def test_reweighting_matches_the_census(agents, data):
    _, margins = data
    c = code(data, "Newtown")
    fit = reweight.rake(agents, reweight.targets_for([c]))
    assert fit.quality() == "good" and fit.worst_gap < 0.01 and fit.effective_residents > 400
    w, cells, target = fit.weights, agent_cells(agents), margins.loc[c]
    got = pd.Series(w).groupby(cells["age_sex"].to_numpy()).sum() / w.sum()
    want = target[[x for x in target.index if x.startswith("age_sex:")]]
    want.index = [x.split(":", 1)[1] for x in want.index]
    assert (got.reindex(want.index).fillna(0) - want / want.sum()).abs().max() < 0.005
    assert np.isclose(w[w > 0].mean(), 1.0) and w.max() <= reweight.CAP * 1.05


def test_areas_differ(agents, data):
    """The same residents, reweighted, look like each place."""
    cells = agent_cells(agents)
    east_asian = {}
    for name in ("Hurstville", "Mosman"):
        w = reweight.rake(agents, reweight.targets_for([code(data, name)])).weights
        east_asian[name] = w[(cells["birthplace"] == "east_asian").to_numpy()].sum() / w.sum()
    assert east_asian["Hurstville"] > 0.3 > 0.1 > east_asian["Mosman"]


def test_unusual_areas_are_flagged(agents, data):
    rough = reweight.rake(agents, reweight.targets_for([code(data, "Cabramatta")]))
    assert rough.quality() == "rough" and rough.gaps["birthplace"] > 0.1       # cap stops a few residents dominating
    campus = reweight.rake(agents, reweight.targets_for([code(data, "Callaghan")]))
    assert campus.skipped == ["age_living"] and campus.weights.sum() > 0        # no private homes on campus


def test_unknown_codes(data):
    with pytest.raises(KeyError):
        reweight.targets_for(["SAL19999"])
