"""Census counts for every NSW suburb, for reweighting the 2,000 residents to a real area.

    python -m src.population.suburbs --tables "data/raw/2021 Census GCP Suburbs and Localities for NSW" \
        --metadata data/raw/Metadata

        --allocation data/raw/asgs-edition-3-2021-allocation-files.zip

Input:  the ABS 2021 Census General Community Profile DataPack for Suburbs and Localities
        (SAL), New South Wales, unzipped (or the zip itself), and its Metadata folder; and the
        ABS ASGS Edition 3 allocation files (data.gov.au, "ASGS Allocation Files (2021)
        Edition 3"), the zip or a folder holding MB_2021_AUST.xlsx and SAL_2021_AUST.xlsx.
Output: data/processed/suburbs/suburbs.csv   code, name, adults (15+), people (all ages), area_sqkm,
                                             region (greater_sydney or rest_of_nsw)
        data/processed/suburbs/margins.csv   per suburb, people aged 15+ in each cell of five tables:
            age_sex      age band x sex                      (G04)
            age_income   broad age x personal income         (G17)
            age_work     broad age x labour force status     (G46)
            age_living   broad age x place in the household  (G27)
            birthplace   country of birth, in 8 groups       (G09)

The same cleaning rules as the Greater Sydney / rest of NSW tables (census_gcp.py):
"not stated" answers are dropped (spreading them across stated answers), employed
people away from work are split between full and part time, and each table is
rescaled so it adds up to the suburb's 15+ population from G04. Broad age groups
(15-24, 25-44, 45-64, 65+) keep every cell populated by enough of the 2,000 residents.

Region: a suburb is in Greater Sydney if its mesh blocks (the ABS's smallest areas) are in
the Greater Sydney capital city area. In 2021 no NSW suburb crosses that boundary, so
there is nothing to split; the majority rule is only a guard.

Small suburbs: the ABS randomly adjusts small counts to protect privacy, so suburbs
with a few hundred people have rough numbers. Choosing neighbouring suburbs together
gives steadier figures.
"""
import argparse
import re
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

from .background import COUNTRIES, COUNTRY_BACKGROUND, _G09_AGE, region_of
from .census_gcp import AGE, AGE_BROAD, LIVING, SEX, _CELL, _income_band

OUT = Path("data/processed/suburbs")
AGE_GROUP = {"15-19": "15-24", "20-24": "15-24", "15-24": "15-24", "25-34": "25-44", "35-44": "25-44",
             "25-44": "25-44", "45-54": "45-64", "55-64": "45-64", "65-74": "65+", "75-84": "65+", "85+": "65+"}
BIRTHPLACE_GROUPS = ["australia", "anglo_celtic", "european", "middle_eastern", "south_asian", "east_asian",
                     "southeast_asian", "other"]
MARGINS = ["age_sex", "age_income", "age_work", "age_living", "birthplace"]


def birthplace_group(country_of_birth: str) -> str:
    """The 8 groups used for reweighting: Australia, or the broad region of the country."""
    if country_of_birth == "australia":
        return "australia"
    region = region_of(COUNTRY_BACKGROUND.get(country_of_birth, ""))
    return region if region in BIRTHPLACE_GROUPS else "other"


def agent_cells(agents: pd.DataFrame) -> pd.DataFrame:
    """Each agent's cell in every margin, labelled the same way as margins.csv."""
    g = agents["age"].map(AGE_GROUP)
    return pd.DataFrame({
        "age_sex": agents["age"] + "|" + agents["sex"],
        "age_income": g + "|" + agents["income"],
        "age_work": g + "|" + agents["work"],
        "age_living": g + "|" + agents["living"],
        "birthplace": agents["country_of_birth"].map(birthplace_group),
    }, index=agents.index)


# ---------------------------------------------------------------------------- reading the DataPack
class Tables:
    """The DataPack, unzipped (a folder of CSVs) or as the zip the ABS provides."""

    def __init__(self, path):
        self.path = Path(path)
        self.zip = zipfile.ZipFile(self.path) if self.path.suffix == ".zip" else None

    def names(self):
        return self.zip.namelist() if self.zip else [p.name for p in self.path.iterdir()]

    def read(self, name, **kw):
        return pd.read_csv(self.zip.open(name) if self.zip else self.path / name, **kw)

    def files(self, table):
        found = sorted(n for n in self.names() if re.search(rf"_{table}[A-Z]?_NSW_SAL\.csv$", n))
        if not found:
            raise FileNotFoundError(f"Census table {table} for suburbs is not in {self.path}")
        return found


def load_meta(metadata_dir) -> pd.DataFrame:
    path = next(Path(metadata_dir).glob("Metadata_2021_GCP_DataPack*.xlsx"))
    meta = pd.read_excel(path, sheet_name="Cell Descriptors Information", header=10).iloc[:, [1, 2, 3]]
    meta.columns = ["short", "long", "file"]
    return meta.dropna(subset=["short"])


def read_long(t: Tables, meta: pd.DataFrame, table: str) -> pd.DataFrame:
    """One census table in long form: code, sex, category, age_raw, count (NSW suburbs only)."""
    frames = []
    for name in t.files(table):
        wide = t.read(name)
        wide = wide[wide.iloc[:, 0].astype(str).str.startswith("SAL1")]          # NSW codes
        frames.append(wide.melt(id_vars=wide.columns[0], var_name="short", value_name="count")
                          .rename(columns={wide.columns[0]: "code"}))
    long = pd.concat(frames).merge(meta[["short", "long"]], on="short", how="left")
    long["count"] = pd.to_numeric(long["count"], errors="coerce").fillna(0)
    parts = long["long"].str.extract(_CELL)
    long["sex"], long["category"], long["age_raw"] = parts[0], parts[1], parts[2]
    return long.dropna(subset=["sex"])


def adults_by_age_sex(t: Tables) -> pd.DataFrame:
    """G04: people aged 15+ by suburb, age band and sex (the base every table is scaled to)."""
    wide = pd.concat([t.read(n).set_index("SAL_CODE_2021") for n in t.files("G04")], axis=1)
    wide = wide[wide.index.astype(str).str.startswith("SAL1")]
    cols = {}
    for col in wide.columns:
        m = re.match(r"Age_yr_(\d+)_(?:\d+|yr_over)_([MF])$", col)
        if not m or int(m.group(1)) < 15:
            continue
        low = int(m.group(1))
        band = ("15-19" if low < 20 else "20-24" if low < 25 else "85+" if low >= 85
                else f"{low // 10 * 10 + 5}-{low // 10 * 10 + 14}" if low % 10 >= 5
                else f"{low // 10 * 10 - 5}-{low // 10 * 10 + 4}")
        cols.setdefault(f"{band}|{'male' if m.group(2) == 'M' else 'female'}", []).append(col)
    return pd.DataFrame({cell: wide[c].apply(pd.to_numeric, errors="coerce").fillna(0).sum(axis=1)
                         for cell, c in cols.items()})


def _scale_to(cells: pd.DataFrame, base_by_group: pd.DataFrame) -> pd.DataFrame:
    """Rescale a broad-age x category table so each suburb's age-group totals match G04.

    In small places the ABS's privacy adjustments can leave an age group empty in one table
    while G04 has people in it; those people get the NSW-wide pattern for their age group.
    A table that is empty for the whole place (the household table on a university campus)
    stays empty, and the reweighting leaves it out."""
    out = cells.copy()
    has_data = cells.sum(axis=1) > 0
    groups = sorted({c.split("|")[0] for c in cells.columns})
    for g in groups:
        cols = [c for c in cells.columns if c.startswith(g + "|")]
        own = cells[cols].sum(axis=1)
        nsw = cells[cols].sum() / cells[cols].sum().sum()
        scaled = cells[cols].mul((base_by_group[g] / own).where(own > 0, 0), axis=0)
        gap = (own == 0) & (base_by_group[g] > 0) & has_data
        scaled.loc[gap] = np.outer(base_by_group.loc[gap, g], nsw.to_numpy())
        out[cols] = scaled
    return out


GCCSA = {"1GSYD": "greater_sydney", "1RNSW": "rest_of_nsw"}


def regions(allocation) -> pd.Series:
    """Suburb code (SAL1xxxx) -> greater_sydney or rest_of_nsw, from the ASGS allocation files."""
    a = Path(allocation)

    def read(name, cols):
        if a.is_dir():
            return pd.read_excel(a / name, usecols=cols, dtype=str)
        with zipfile.ZipFile(a) as z:
            with z.open(name) as f:
                return pd.read_excel(f, usecols=cols, dtype=str)

    mb = read("MB_2021_AUST.xlsx", ["MB_CODE_2021", "GCCSA_CODE_2021", "STATE_CODE_2021"])
    sal = read("SAL_2021_AUST.xlsx", ["MB_CODE_2021", "SAL_CODE_2021", "STATE_CODE_2021"])
    m = sal[sal["STATE_CODE_2021"] == "1"].merge(mb[mb["STATE_CODE_2021"] == "1"], on="MB_CODE_2021")
    m = m[m["GCCSA_CODE_2021"].isin(GCCSA)]          # skip the non-spatial "no usual address" codes
    region = (m.groupby("SAL_CODE_2021")["GCCSA_CODE_2021"].agg(lambda g: g.value_counts().idxmax()).map(GCCSA))
    region.index = "SAL" + region.index
    return region


def build(tables_path, metadata_dir, out_dir=OUT, allocation=None) -> dict:
    t, meta = Tables(tables_path), load_meta(metadata_dir)
    age_sex = adults_by_age_sex(t)
    adults = age_sex.sum(axis=1)
    by_group = pd.DataFrame({g: age_sex[[c for c in age_sex.columns if AGE_GROUP[c.split("|")[0]] == g]].sum(axis=1)
                             for g in ["15-24", "25-44", "45-64", "65+"]})

    def broad(long, age_map, value_map, table):
        x = long[long["sex"].isin(SEX) & long["age_raw"].isin(age_map)].copy()
        x["group"] = x["age_raw"].map(age_map).map(AGE_GROUP)
        x["value"] = x["category"].map(value_map)
        x = x.dropna(subset=["value"])
        cells = x.pivot_table(index="code", columns=[x["group"] + "|" + x["value"]], values="count",
                              aggfunc="sum", fill_value=0)
        cells.columns = [c if isinstance(c, str) else c[-1] for c in cells.columns]
        return _scale_to(cells.reindex(age_sex.index, fill_value=0), by_group)

    income = broad(read_long(t, meta, "G17"), AGE, _income_band, "G17")

    work_long = read_long(t, meta, "G46")
    work_long = work_long[work_long["sex"].isin(SEX) & work_long["age_raw"].isin(AGE)]
    w = work_long.pivot_table(index=["code", "age_raw"], columns="category", values="count", aggfunc="sum", fill_value=0)
    ft, pt = w["Employed_worked_Full_time"], w["Employed_worked_Part_time"]
    unknown = w["Employed_away_from_work"] + w["Hours_worked_not_stated"]
    share_ft = (ft / (ft + pt)).fillna(0.5)
    w = pd.DataFrame({"full_time": ft + unknown * share_ft, "part_time": pt + unknown * (1 - share_ft),
                      "unemployed": w["Total_unemployed"], "not_in_labour_force": w["Not_in_the_labour_force"]})
    w = w.stack().rename("count").reset_index().rename(columns={"level_2": "work"})
    w["group"] = w["age_raw"].map(AGE).map(AGE_GROUP)
    work = w.pivot_table(index="code", columns=[w["group"] + "|" + w["work"]], values="count", aggfunc="sum", fill_value=0)
    work.columns = [c if isinstance(c, str) else c[-1] for c in work.columns]
    work = _scale_to(work.reindex(age_sex.index, fill_value=0), by_group)

    living = broad(read_long(t, meta, "G27"), AGE_BROAD, LIVING, "G27")

    cob = read_long(t, meta, "G09")
    cob = cob[cob["sex"].isin(SEX) & cob["age_raw"].isin(_G09_AGE) & cob["category"].isin(COUNTRIES)].copy()
    cob["value"] = cob["category"].map(lambda c: birthplace_group(COUNTRIES[c][0]))
    birth = cob.pivot_table(index="code", columns="value", values="count", aggfunc="sum", fill_value=0)
    birth = birth.reindex(index=age_sex.index, columns=BIRTHPLACE_GROUPS, fill_value=0)
    birth = birth.mul((adults / birth.sum(axis=1)).where(birth.sum(axis=1) > 0, 0), axis=0)

    margins = pd.concat({"age_sex": age_sex, "age_income": income, "age_work": work, "age_living": living,
                         "birthplace": birth}, axis=1)
    margins.columns = [f"{m}:{c}" for m, c in margins.columns]
    margins = margins.round(1)
    margins.index.name = "code"

    names = pd.read_excel(next(Path(metadata_dir).glob("2021Census_geog_desc*.xlsx")),
                          sheet_name="2021_ASGS_Non_ABS_Structures")
    names = names[names["ASGS_Structure"] == "SAL"].set_index("Census_Code_2021")
    people = t.read(t.files("G01")[0], usecols=["SAL_CODE_2021", "Tot_P_P"]).set_index("SAL_CODE_2021")["Tot_P_P"]
    suburbs = pd.DataFrame({
        "name": names["Census_Name_2021"].reindex(margins.index).str.replace(r" \(NSW\)$", "", regex=True),
        "adults": adults.round().astype(int),
        "people": people.reindex(margins.index).fillna(0).astype(int),
        "area_sqkm": names["Area sqkm"].reindex(margins.index).round(2),
    })
    suburbs.index.name = "code"
    if allocation is not None:
        suburbs["region"] = regions(allocation).reindex(suburbs.index)
    # some localities are national parks or bushland; and the ABS's "No usual address" and
    # "Migratory - Offshore - Shipping" entries are not places
    keep = (suburbs["adults"] > 0) & ~suburbs["name"].str.match(r"(No usual address|Migratory)")
    if "region" in suburbs and suburbs.loc[keep, "region"].isna().any():
        raise ValueError("suburbs with no region: " + ", ".join(suburbs.index[keep & suburbs["region"].isna()][:10]))
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    suburbs[keep].sort_values("name").to_csv(out_dir / "suburbs.csv")
    margins[keep].to_csv(out_dir / "margins.csv")
    return {"suburbs": suburbs[keep], "margins": margins[keep]}


def main():
    p = argparse.ArgumentParser(description="Census counts for every NSW suburb")
    p.add_argument("--tables", default="data/raw/2021 Census GCP Suburbs and Localities for NSW",
                   help="the unzipped SAL DataPack folder, or the zip")
    p.add_argument("--metadata", default="data/raw/Metadata", help="the DataPack's Metadata folder")
    p.add_argument("--allocation", default="data/raw/asgs-edition-3-2021-allocation-files.zip",
                   help="the ASGS Edition 3 allocation files zip (or folder), for each suburb's region")
    p.add_argument("--out", default=str(OUT))
    a = p.parse_args()
    r = build(a.tables, a.metadata, a.out, a.allocation)
    s = r["suburbs"]
    print(f"{len(s):,} suburbs with adults; {int(s['adults'].sum()):,} adults aged 15+ in NSW")
    print(", ".join(f"{n:,} in {k.replace('_', ' ')}" for k, n in s["region"].value_counts().items()))
    print(f"{(s['adults'] >= 1000).sum():,} suburbs have 1,000+ adults; {(s['adults'] < 200).sum():,} have under 200")
    print(f"wrote {a.out}/suburbs.csv and margins.csv ({r['margins'].shape[1]} counts per suburb)")


if __name__ == "__main__":
    main()
