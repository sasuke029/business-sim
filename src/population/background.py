"""Cultural background: country of birth and family background for every agent.

Usage (from the project root, after Layer C):
    python -m src.population.background --datapack data/raw/2021_GCP_GCCSA_for_NSW_short-header.zip

Reads   the 2021 Census DataPack (tables G08 and G09), data/processed/agents.csv
Writes  data/processed/background/country_of_birth.csv   G09 in tidy form
        data/processed/background/australian_born.csv    family background of Australian-born people
        data/processed/background/parameters.json        second-generation share and notes
        data/processed/agents.csv                        with three new columns
        outputs/validation/background_checks.csv

New columns:
    country_of_birth      e.g. australia, china, india, lebanon, other_overseas
    generation            first (born overseas), second (born here, a parent born
                          overseas), third_plus (born here, both parents born here)
    cultural_background   e.g. chinese, lebanese, english, aboriginal_australian

Once the tables exist, `python -m src.population.layer_c` adds the columns
again by itself, so rebuilding Layer C does not lose them.

Method and the approximations it makes:
- Country of birth comes from G09 (country of birth by age by sex) for each
  location, using the census age bands 15-24, 25-44, 45-54, ... "Not stated"
  is dropped, which spreads it across stated answers. The ~50 countries the
  census lists by name are kept; "born elsewhere" becomes other_overseas.
- People born overseas take their background from their country (born in
  Lebanon -> lebanese). For some countries this is rough: many people born in
  Fiji have Indian heritage, many born in Malaysia or Singapore have Chinese
  heritage.
- People born in Australia: G08 (ancestry by parents' birthplace) gives
  ancestry for people with at least one parent born overseas, and for people
  whose parents were both born here. The first group mixes migrants with their
  Australian-born children. To estimate the children only (the second
  generation), each migrant counted in G09 is removed once from the ancestry
  their country maps to (China -> Chinese). Migrants from countries with no
  matching ancestry are removed from "Other". The second generation's "Other"
  share is then split across those countries in proportion to their migrants.
- G08 lets a person give two ancestries, so the shares are shares of
  answers, not of people.
- The second-generation share and their backgrounds cover all ages and both
  sexes. In reality, young adults are more often second generation than older
  people.
- For the third generation, the "Other" answer is dropped and its share spread
  over the named ancestries.
"""
import argparse
import json
import re
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

from .census_gcp import LOCATIONS, _load_meta, _read_table
from .names import add_names

SEED = 2021          # own seed, so adding this step never changes Layer C's draws

# census name: (agent value, display name, background, G08 ancestry or None)
COUNTRIES = {
    "Australia": ("australia", "Australia", None, None),
    "Afghanistan": ("afghanistan", "Afghanistan", "afghan", None),
    "Bangladesh": ("bangladesh", "Bangladesh", "bangladeshi", None),
    "Bosnia_and_Herzegovina": ("bosnia", "Bosnia and Herzegovina", "bosnian", None),
    "Brazil": ("brazil", "Brazil", "brazilian", None),
    "Cambodia": ("cambodia", "Cambodia", "cambodian", None),
    "Canada": ("canada", "Canada", "canadian", None),
    "Chile": ("chile", "Chile", "chilean", None),
    "China_excludes_SARs_and_Taiwan": ("china", "China", "chinese", "Chinese"),
    "Croatia": ("croatia", "Croatia", "croatian", "Croatian"),
    "Egypt": ("egypt", "Egypt", "egyptian", None),
    "England": ("england", "England", "english", "English"),
    "Fiji": ("fiji", "Fiji", "fijian", None),
    "France": ("france", "France", "french", "French"),
    "Germany": ("germany", "Germany", "german", "German"),
    "Greece": ("greece", "Greece", "greek", "Greek"),
    "Hong_Kong_SAR_of_China": ("hong_kong", "Hong Kong", "chinese", "Chinese"),
    "India": ("india", "India", "indian", "Indian"),
    "Indonesia": ("indonesia", "Indonesia", "indonesian", None),
    "Iran": ("iran", "Iran", "iranian", None),
    "Iraq": ("iraq", "Iraq", "iraqi", None),
    "Ireland": ("ireland", "Ireland", "irish", "Irish"),
    "Italy": ("italy", "Italy", "italian", "Italian"),
    "Japan": ("japan", "Japan", "japanese", None),
    "Korea_Republic_of_South": ("south_korea", "South Korea", "korean", "Korean"),
    "Lebanon": ("lebanon", "Lebanon", "lebanese", "Lebanese"),
    "Malaysia": ("malaysia", "Malaysia", "malaysian", None),
    "Malta": ("malta", "Malta", "maltese", "Maltese"),
    "Mauritius": ("mauritius", "Mauritius", "mauritian", None),
    "Myanmar": ("myanmar", "Myanmar", "burmese", None),
    "Nepal": ("nepal", "Nepal", "nepalese", None),
    "Netherlands": ("netherlands", "the Netherlands", "dutch", "Dutch"),
    "New_Zealand": ("new_zealand", "New Zealand", "new_zealander", "New_Zealander"),
    "North_Macedonia": ("north_macedonia", "North Macedonia", "macedonian", "Macedonian"),
    "Pakistan": ("pakistan", "Pakistan", "pakistani", None),
    "Papua_New_Guinea": ("papua_new_guinea", "Papua New Guinea", "papua_new_guinean", None),
    "Philippines": ("philippines", "the Philippines", "filipino", "Filipino"),
    "Poland": ("poland", "Poland", "polish", "Polish"),
    "Samoa": ("samoa", "Samoa", "samoan", "Samoan"),
    "Scotland": ("scotland", "Scotland", "scottish", "Scottish"),
    "Singapore": ("singapore", "Singapore", "singaporean", None),
    "South_Africa": ("south_africa", "South Africa", "south_african", "South_African"),
    "Sri_Lanka": ("sri_lanka", "Sri Lanka", "sri_lankan", "Sri_Lankan"),
    "Taiwan": ("taiwan", "Taiwan", "taiwanese", "Chinese"),
    "Thailand": ("thailand", "Thailand", "thai", None),
    "Turkey": ("turkey", "Turkey", "turkish", None),
    "United_States_of_America": ("usa", "the United States", "american", None),
    "Vietnam": ("vietnam", "Vietnam", "vietnamese", "Vietnamese"),
    "Wales": ("wales", "Wales", "welsh", "Welsh"),
    "Zimbabwe": ("zimbabwe", "Zimbabwe", "zimbabwean", None),
    "Born_elsewhere": ("other_overseas", None, "other_overseas", None),
}
COUNTRY_DISPLAY = {v[0]: v[1] for v in COUNTRIES.values()}
COUNTRY_BACKGROUND = {v[0]: v[2] for v in COUNTRIES.values() if v[2]}

# G08 ancestry -> background value
ANCESTRY_BACKGROUND = {"Australian_Aboriginal": "aboriginal_australian"}
BACKGROUND_DISPLAY = {"aboriginal_australian": "Aboriginal Australian", "maori": "Māori",
                      "new_zealander": "New Zealander", "sri_lankan": "Sri Lankan",
                      "south_african": "South African", "papua_new_guinean": "Papua New Guinean",
                      "other_overseas": "migrant"}

# Broad groups, for checks and summaries. A rough grouping, not an identity.
REGIONS = {
    "anglo_celtic": ["australian", "english", "irish", "scottish", "welsh", "new_zealander", "american",
                     "canadian", "south_african", "zimbabwean"],
    "aboriginal": ["aboriginal_australian"],
    "european": ["italian", "greek", "german", "maltese", "dutch", "croatian", "polish", "spanish", "french",
                 "serbian", "russian", "macedonian", "hungarian", "bosnian"],
    "middle_eastern": ["lebanese", "iraqi", "iranian", "egyptian", "turkish", "afghan"],
    "south_asian": ["indian", "nepalese", "sri_lankan", "bangladeshi", "pakistani"],
    "east_asian": ["chinese", "taiwanese", "korean", "japanese"],
    "southeast_asian": ["vietnamese", "filipino", "thai", "cambodian", "indonesian", "malaysian",
                        "singaporean", "burmese"],
    "pacific": ["samoan", "maori", "fijian", "papua_new_guinean"],
    "latin_american": ["brazilian", "chilean"],
}
_REGION_OF = {bg: r for r, bgs in REGIONS.items() for bg in bgs}


def region_of(background: str) -> str:
    """Broad group for a background value; 'other' if it has none (e.g. other_overseas)."""
    return _REGION_OF.get(background, "other")


# agent age band -> G09 age band
AGE_TO_COB = {"15-19": "15-24", "20-24": "15-24", "25-34": "25-44", "35-44": "25-44",
              "45-54": "45-54", "55-64": "55-64", "65-74": "65-74", "75-84": "75-84", "85+": "85+"}
_G09_AGE = {"15_24_years": "15-24", "25_44_years": "25-44", "45_54_years": "45-54",
            "55_64_years": "55-64", "65_74_years": "65-74", "75_84_years": "75-84",
            "85_years_and_over": "85+"}
_PARENTS = r"(Both_parents_born_overseas|Father_only_born_overseas|Mother_only_born_overseas|" \
           r"Both_parents_born_in_Australia|Birthplace_not_stated|Total_responses)"
OVERSEAS_PARENT = ["Both_parents_born_overseas", "Father_only_born_overseas", "Mother_only_born_overseas"]


def background_label(value: str) -> str:
    return BACKGROUND_DISPLAY.get(value, value.replace("_", " ").title())


def ancestry_to_background(ancestry: str) -> str:
    return ANCESTRY_BACKGROUND.get(ancestry, ancestry.lower())


# ---------------------------------------------------------------- census tables

def country_of_birth_table(z, meta) -> pd.DataFrame:
    """G09 for people aged 15+: location, age_band, sex, country_of_birth, count."""
    t = _read_table(z, meta[meta["file"].astype(str).str.startswith("G09")], "G09")
    t = t[t["sex"].isin(["MALES", "FEMALES"]) & t["age_raw"].isin(_G09_AGE)
          & t["category"].isin(COUNTRIES)].copy()
    t["sex"] = t["sex"].map({"MALES": "male", "FEMALES": "female"})
    t["age_band"] = t["age_raw"].map(_G09_AGE)
    t["country_of_birth"] = t["category"].map(lambda c: COUNTRIES[c][0])
    return t.groupby(["location", "age_band", "sex", "country_of_birth"], as_index=False)["count"].sum()


def migrants_all_ages(z, meta) -> pd.DataFrame:
    """G09 overseas-born people of all ages: location, census country name, count."""
    t = _read_table(z, meta[meta["file"].astype(str).str.startswith("G09")], "G09")
    t = t[(t["sex"] == "PERSONS") & (t["age_raw"] == "Total") & t["category"].isin(COUNTRIES)
          & (t["category"] != "Australia")]
    return t.groupby(["location", "category"], as_index=False)["count"].sum()


def ancestry_table(z, meta) -> pd.DataFrame:
    """G08 in long form: location, ancestry, parents, count."""
    g8 = meta[meta["file"].astype(str).str.startswith("G08")]
    name = next(n for n in z.namelist() if re.search(r"_G08_NSW_GCCSA\.csv$", n))
    wide = pd.read_csv(z.open(name))
    long = wide.melt(id_vars=wide.columns[0], var_name="short", value_name="count")
    long = long.rename(columns={wide.columns[0]: "code"}).merge(g8[["short", "long"]], on="short")
    parts = long["long"].str.extract(rf"^(.*)_{_PARENTS}$")
    long["ancestry"], long["parents"] = parts[0], parts[1]
    long["location"] = long["code"].map(LOCATIONS)
    long["count"] = pd.to_numeric(long["count"], errors="coerce").fillna(0)
    return long.dropna(subset=["location", "ancestry"])[["location", "ancestry", "parents", "count"]]


def australian_born_backgrounds(ancestry: pd.DataFrame, migrants: pd.DataFrame):
    """Estimate (second-generation share, background shares) for Australian-born people.

    ancestry: location, ancestry, parents, count   (G08)
    migrants: location, category, count            (G09, all ages, overseas-born only)
    Returns  (dict location -> second-generation share,
              DataFrame location, generation, cultural_background, share)
    """
    rows, second_share = [], {}
    skip = {"Total_Persons", "Ancestry_not_stated"}
    for loc in sorted(ancestry["location"].unique()):
        a = ancestry[ancestry["location"] == loc]
        m = migrants[migrants["location"] == loc]
        persons = a[a["ancestry"] == "Total_Persons"].set_index("parents")["count"]
        overseas_parent_people = persons.reindex(OVERSEAS_PARENT).fillna(0).sum()
        second = max(overseas_parent_people - m["count"].sum(), 0.0)
        third = persons.get("Both_parents_born_in_Australia", 0.0)
        second_share[loc] = float(second / (second + third)) if second + third else 0.0

        # second generation: answers with a parent born overseas, minus migrants
        resp = (a[a["parents"].isin(OVERSEAS_PARENT) & ~a["ancestry"].isin(skip)]
                .groupby("ancestry")["count"].sum())
        mapped = m["category"].map(lambda c: COUNTRIES[c][3] or "Other")
        resp = resp.sub(m.groupby(mapped)["count"].sum(), fill_value=0).clip(lower=0)
        other = resp.pop("Other") if "Other" in resp else 0.0
        shares = {ancestry_to_background(k): v for k, v in resp.items() if v > 0}
        unmapped = m[m["category"].map(lambda c: COUNTRIES[c][3] is None)
                     & (m["category"] != "Born_elsewhere")]
        if other > 0 and unmapped["count"].sum() > 0:
            for c, n in zip(unmapped["category"], unmapped["count"]):
                bg = COUNTRIES[c][2]
                shares[bg] = shares.get(bg, 0.0) + other * n / unmapped["count"].sum()
        total = sum(shares.values())
        rows += [(loc, "second", k, v / total) for k, v in shares.items()]

        # third generation and beyond
        resp3 = a[(a["parents"] == "Both_parents_born_in_Australia")
                  & ~a["ancestry"].isin(skip | {"Other"})].groupby("ancestry")["count"].sum()
        resp3 = resp3[resp3 > 0]
        rows += [(loc, "third_plus", ancestry_to_background(k), v / resp3.sum()) for k, v in resp3.items()]
    table = pd.DataFrame(rows, columns=["location", "generation", "cultural_background", "share"])
    table = table.groupby(["location", "generation", "cultural_background"], as_index=False)["share"].sum()
    return second_share, table


def convert(datapack, out_dir="data/processed/background") -> dict:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(datapack) as z:
        meta = _load_meta(z)
        cob = country_of_birth_table(z, meta)
        second_share, heritage = australian_born_backgrounds(ancestry_table(z, meta), migrants_all_ages(z, meta))
    cob.to_csv(out_dir / "country_of_birth.csv", index=False)
    heritage.round(6).to_csv(out_dir / "australian_born.csv", index=False)
    params = {"second_generation_share_of_australian_born": {k: round(v, 4) for k, v in second_share.items()},
              "seed": SEED,
              "sources": "2021 Census GCP: G09 country of birth by age by sex; G08 ancestry by parents' birthplace",
              "notes": "See the top of src/population/background.py for the method and its approximations."}
    (out_dir / "parameters.json").write_text(json.dumps(params, indent=2))
    return {"cob": cob, "heritage": heritage, "params": params}


def load_tables(tables_dir="data/processed/background"):
    d = Path(tables_dir)
    params = json.loads((d / "parameters.json").read_text())
    return (pd.read_csv(d / "country_of_birth.csv"), pd.read_csv(d / "australian_born.csv"), params)


def tables_exist(tables_dir="data/processed/background") -> bool:
    d = Path(tables_dir)
    return all((d / f).exists() for f in ("country_of_birth.csv", "australian_born.csv", "parameters.json"))


# ---------------------------------------------------------------- agents

def add_background(agents: pd.DataFrame, cob: pd.DataFrame, heritage: pd.DataFrame,
                   params: dict, seed: int = SEED) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    out = agents.drop(columns=["country_of_birth", "generation", "cultural_background"], errors="ignore").copy()
    band = out["age"].map(AGE_TO_COB)
    if band.isna().any():
        raise ValueError(f"unknown age bands: {sorted(out.loc[band.isna(), 'age'].unique())}")
    country = np.empty(len(out), dtype=object)
    cells = cob.set_index(["location", "age_band", "sex"]).sort_index()
    for key, idx in out.groupby([out["location"], band, out["sex"]]).indices.items():
        cell = cells.loc[key]
        p = (cell["count"] / cell["count"].sum()).to_numpy()
        country[idx] = rng.choice(cell["country_of_birth"].to_numpy(), size=len(idx), p=p)
    out["country_of_birth"] = country

    generation = np.where(country == "australia", "", "first").astype(object)
    background = np.array([COUNTRY_BACKGROUND.get(c, "") for c in country], dtype=object)
    second_share = params["second_generation_share_of_australian_born"]
    for loc in out["location"].unique():
        idx = np.flatnonzero((out["location"].to_numpy() == loc) & (country == "australia"))
        if not len(idx):
            continue
        gen = np.where(rng.random(len(idx)) < second_share[loc], "second", "third_plus")
        generation[idx] = gen
        for g in ("second", "third_plus"):
            sub = idx[gen == g]
            cell = heritage[(heritage["location"] == loc) & (heritage["generation"] == g)]
            p = (cell["share"] / cell["share"].sum()).to_numpy()
            background[sub] = rng.choice(cell["cultural_background"].to_numpy(), size=len(sub), p=p)
    out["generation"] = generation
    out["cultural_background"] = background
    return out


def checks(agents: pd.DataFrame, cob: pd.DataFrame, params: dict, top: int = 12) -> pd.DataFrame:
    """Agents vs census: share born in each country (people 15+), and second-generation share."""
    rows = []
    w = agents["weight"] if "weight" in agents else pd.Series(1.0, index=agents.index)
    for loc in sorted(agents["location"].unique()):
        census = cob[cob["location"] == loc].groupby("country_of_birth")["count"].sum()
        census = census / census.sum()
        mine = agents["location"] == loc
        synth = w[mine].groupby(agents.loc[mine, "country_of_birth"]).sum() / w[mine].sum()
        for c in census.sort_values(ascending=False).index[:top]:
            rows.append((loc, "country_of_birth", c, census[c], synth.get(c, 0.0)))
        rest = census.sort_values(ascending=False).index[top:]
        rows.append((loc, "country_of_birth", "all other countries", census[rest].sum(),
                     synth.reindex(rest).fillna(0).sum()))
        aus = mine & (agents["country_of_birth"] == "australia")
        if aus.any():
            rows.append((loc, "generation", "second (of Australian-born)",
                         params["second_generation_share_of_australian_born"][loc],
                         w[aus & (agents["generation"] == "second")].sum() / w[aus].sum()))
    t = pd.DataFrame(rows, columns=["location", "attribute", "category", "census_share", "agent_share"])
    t["difference_pts"] = ((t["agent_share"] - t["census_share"]) * 100).round(1)
    t[["census_share", "agent_share"]] = t[["census_share", "agent_share"]].round(4)
    return t


def build(datapack=None, processed="data/processed", report="outputs/validation"):
    processed, report = Path(processed), Path(report)
    tables_dir = processed / "background"
    if datapack:
        convert(datapack, tables_dir)
    elif not tables_exist(tables_dir):
        raise FileNotFoundError(f"No tables in {tables_dir}; pass --datapack once to build them")
    cob, heritage, params = load_tables(tables_dir)
    agents = add_background(pd.read_csv(processed / "agents.csv"), cob, heritage, params)
    agents = add_names(agents)
    agents.to_csv(processed / "agents.csv", index=False)
    table = checks(agents, cob, params)
    report.mkdir(parents=True, exist_ok=True)
    table.to_csv(report / "background_checks.csv", index=False)
    return agents, table


def main():
    p = argparse.ArgumentParser(description="Add country of birth and cultural background to the agents")
    p.add_argument("--datapack", help="Census DataPack zip (needed the first time, to build the tables)")
    p.add_argument("--processed", default="data/processed")
    p.add_argument("--report", default="outputs/validation")
    a = p.parse_args()
    agents, table = build(a.datapack, a.processed, a.report)
    pd.set_option("display.width", 200)
    print(table.to_string(index=False))
    print("\nMost common backgrounds among agents:")
    print(agents["cultural_background"].value_counts().head(15).to_string())


if __name__ == "__main__":
    main()
