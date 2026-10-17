"""
NTTS 2027 analysis script
Reproducible integration of Eurostat ICT usage (AI) and SBS statistics.

Reads only the raw files in 02_data/raw (never changes them) and writes all
results to 05_outputs.

Run from VS Code: open the NTTS2027 folder, open this file, press Run.
Or in the terminal:  python 03_code/ntts_analysis.py
Needs: pip install pandas openpyxl
"""

import datetime as dt
import hashlib
import json
import xml.etree.ElementTree as ET
from pathlib import Path

import pandas as pd

# ------------------------------------------------------------------ paths
ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "02_data" / "raw"
META = RAW / "metadata"
OUT = ROOT / "05_outputs"
PROC = ROOT / "02_data" / "processed"

FILES = {
    "ai": "isoc_eb_ai_TANY-TPVSG_2021-2025_20261010.csv",
    "sbs": "sbs_sc_ovw_ENT-EMP_2021-2024_20261010.csv",
    "sbs_tot": "sbs_sc_ovw_ENT-EMP_TOTAL-0-9_2021-2024_20261010.csv",
    "sbs_inc": "sbs_sc_ovw_ENT-EMP_included-sectors_2021-2024_20261010.csv",
    "ai_nace": "isoc_eb_ain2_TANY_by-sector_2021-2024_20261010.csv",
    "con_ai": "isoc_eb_ai_constraint_20261010.xml",
    "con_sbs": "sbs_sc_ovw_constraint_20261010.xml",
    "refpop": "ict_reference_population_2009-2025_20261010.xlsx",
}

# ------------------------------------------------------------------ settings
YEARS = ["2021", "2023", "2024"]
EU = "EU27_2020"
MS = ["BE", "BG", "CZ", "DK", "DE", "EE", "IE", "EL", "ES", "FR", "HR", "IT",
      "CY", "LV", "LT", "LU", "HU", "MT", "NL", "AT", "PL", "PT", "RO", "SI",
      "SK", "FI", "SE"]
TOTAL = "B-S_X_O_S94"
EXCL = ["B", "K", "P", "Q", "R", "S952", "S96"]
INCL = ["C", "D", "E", "F", "G", "H", "I", "J", "L", "M", "N", "S951"]
SBS_SIZES = ["10-19", "20-49", "50-249", "GE250"]
HARM = ["10-49", "50-249", "GE250"]
TOL = 0.5  # percentage points

SIZE_LABELS = {"From 10 to 49 persons employed": "10-49",
               "From 50 to 249 persons employed": "50-249",
               "250 persons employed or more": "GE250",
               "10 persons employed or more": "GE10"}


# ------------------------------------------------------------------ helpers
def find(folder, name):
    """Find a file even if Windows added a double extension (.xml.xml)."""
    p = folder / name
    if p.exists():
        return p
    alt = folder / (name + Path(name).suffix)
    if alt.exists():
        return alt
    raise FileNotFoundError(f"Missing file: {p}")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def code(s):
    """'AT:Austria' -> 'AT' (files downloaded with labels=both)."""
    return s.astype(str).str.split(":", n=1).str[0]


def load_sdmx_csv(path, dims):
    df = pd.read_csv(path, dtype=str)
    for d in dims:
        if d in df.columns:
            df[d] = code(df[d])
    df["v"] = pd.to_numeric(df["OBS_VALUE"], errors="coerce")
    df["year"] = df["TIME_PERIOD"].astype(str)
    df["conf"] = df.get("CONF_STATUS", pd.Series(index=df.index)).fillna("").eq("C")
    df["flag"] = df.get("OBS_FLAG", pd.Series(index=df.index)).fillna("")
    return df


def wavg(p, w):
    ok = p.notna() & w.notna()
    return (p[ok] * w[ok]).sum() / w[ok].sum() if ok.any() else float("nan")


# ------------------------------------------------------------------ 1. inputs
def load_all():
    paths = {k: find(META if k.startswith("con") or k == "refpop" else RAW, v)
             for k, v in FILES.items()}
    inputs = {k: {"file": p.name, "sha256": sha(p)} for k, p in paths.items()}

    sbs_dims = ["indic_sbs", "nace_r2", "size_emp", "geo"]
    sbs = load_sdmx_csv(paths["sbs"], sbs_dims)
    sbs_tot = load_sdmx_csv(paths["sbs_tot"], sbs_dims)
    sbs_inc = load_sdmx_csv(paths["sbs_inc"], sbs_dims)
    ai_nace = load_sdmx_csv(paths["ai_nace"], ["size_emp", "nace_r2", "geo", "indic_is", "unit"])

    # The first AI file was downloaded with labels only: map labels to codes.
    raw_geo = pd.read_csv(paths["sbs"], dtype=str)["geo"].unique()
    geo_map = {g.split(":", 1)[1]: g.split(":", 1)[0] for g in raw_geo}
    ai = pd.read_csv(paths["ai"], dtype=str)
    ai = ai[ai["indic_is"].str.startswith("Enterprises using at least")].copy()
    ai["geo"] = ai["geo"].map(geo_map).fillna(ai["geo"])
    ai["size"] = ai["size_emp"].map(SIZE_LABELS)
    ai["p"] = pd.to_numeric(ai["OBS_VALUE"], errors="coerce")
    ai["year"] = ai["TIME_PERIOD"].astype(str)
    ai["flag"] = ai["OBS_FLAG"].fillna("")

    rp = pd.read_excel(paths["refpop"], sheet_name=0, header=1)
    return paths, inputs, sbs, sbs_tot, sbs_inc, ai, ai_nace, rp


# ------------------------------------------------------------------ 2. SDMX check
def constraint_codes(path):
    ns = "{http://www.sdmx.org/resources/sdmxml/schemas/v3_0/structure}"
    root = ET.parse(path).getroot()
    return {kv.get("id"): {v.text for v in kv.findall(ns + "Value")}
            for kv in root.iter(ns + "KeyValue")}


def sdmx_comparison(paths):
    a, b = constraint_codes(paths["con_ai"]), constraint_codes(paths["con_sbs"])
    rows = []
    for dim in ["size_emp", "nace_r2", "geo", "TIME_PERIOD"]:
        A, B = a.get(dim, set()), b.get(dim, set())
        rows.append(dict(dimension=dim, shared=len(A & B),
                         ict_only=len(A - B), sbs_only=len(B - A),
                         shared_codes=", ".join(sorted(A & B)) if dim != "nace_r2" else "",
                         ict_only_codes=", ".join(sorted(A - B)),
                         sbs_only_codes=", ".join(sorted(B - A)) if dim != "nace_r2" else f"{len(B - A)} codes"))
    checks = {
        "excluded_sectors_in_sbs": all(c in b["nace_r2"] for c in EXCL + [TOTAL]),
        "included_sectors_in_sbs": all(c in b["nace_r2"] for c in INCL),
        "sbs_has_10_49": "10-49" in b["size_emp"],
        "sbs_has_10_19_and_20_49": {"10-19", "20-49"} <= b["size_emp"],
    }
    return pd.DataFrame(rows), checks


# ------------------------------------------------------------------ 3. coverage
def rebuild(sbs, sbs_inc, sbs_tot):
    keys = ["indic_sbs", "geo", "year", "size_emp"]
    w = sbs.pivot_table(index=keys, columns="nace_r2", values="v",
                        aggfunc="first", dropna=False)
    for c in [TOTAL] + EXCL:
        if c not in w:
            w[c] = float("nan")
    out = pd.DataFrame(index=w.index)
    out["total"] = w[TOTAL]
    out["n_hidden_excl"] = w[EXCL].isna().sum(axis=1)
    out["subtractive_strict"] = w[TOTAL] - w[EXCL].sum(axis=1, min_count=len(EXCL))
    out["lenient"] = w[TOTAL] - w[EXCL].sum(axis=1, min_count=0)

    wi = sbs_inc.pivot_table(index=keys, columns="nace_r2", values="v",
                             aggfunc="first", dropna=False)
    out["additive_strict"] = wi.reindex(columns=INCL).sum(axis=1, min_count=len(INCL)).reindex(out.index)
    out["combined_strict"] = out["subtractive_strict"].fillna(out["additive_strict"])
    out["methods_diff"] = out["additive_strict"] - out["subtractive_strict"]

    # Bounds: a hidden excluded cell lies between 0 and what the sector's
    # 10+ total (TOTAL minus 0-9) leaves after the published size classes.
    t = sbs_tot.pivot_table(index=["indic_sbs", "geo", "year", "nace_r2"],
                            columns="size_emp", values="v", aggfunc="first")
    ge10 = (t["TOTAL"] - t["0-9"]).rename("ge10")
    known = sbs[sbs.nace_r2.isin(EXCL)].groupby(["indic_sbs", "geo", "year", "nace_r2"])["v"].sum(min_count=0)
    remainder = (ge10 - known).rename("remainder")
    hidden = sbs[sbs.nace_r2.isin(EXCL) & sbs.v.isna()][["indic_sbs", "geo", "year", "nace_r2", "size_emp"]]
    hidden = hidden.join(remainder, on=["indic_sbs", "geo", "year", "nace_r2"])
    hidden["remainder"] = hidden["remainder"].clip(lower=0)
    max_hidden = hidden.groupby(keys)["remainder"].sum(min_count=1)
    out["upper"] = out["lenient"]
    out["lower"] = out["lenient"] - max_hidden.reindex(out.index)
    out.loc[out["n_hidden_excl"] == 0, "lower"] = out["lenient"]
    unbounded = hidden[hidden["remainder"].isna()].groupby(keys).size()
    out.loc[out.index.isin(unbounded.index), "lower"] = float("nan")
    # Second valid lower bound: the aligned count equals the sum of the included
    # sectors, so the sum of the published included cells (hidden ones counted
    # as 0) cannot exceed it. It also covers cells whose sector total is hidden.
    out["additive_zero"] = wi.reindex(columns=INCL).sum(axis=1, min_count=1).reindex(out.index)
    out["lower_valid"] = out[["lower", "additive_zero"]].max(axis=1)
    out.loc[out["lenient"].isna(), "lower_valid"] = float("nan")
    # Conflict rule (decided before rerun, 11 Oct 2026): where published
    # components imply more than the published total allows (additive_zero >
    # lenient, 1-2 units), neither source is preferred. The interval is widened
    # to cover both: lower bound as before, upper bound raised to the
    # component sum. The zero-treatment estimate itself stays at the total.
    out["conflict"] = out["additive_zero"] > out["lenient"]
    out["upper_valid"] = out[["lenient", "additive_zero"]].max(axis=1)
    out.loc[out["lenient"].isna(), "upper_valid"] = float("nan")
    out["lower_valid"] = out[["lower_valid", "lenient"]].min(axis=1, skipna=False)
    return out.reset_index(), hidden


def harmonise(cells, col):
    x = cells.pivot_table(index=["indic_sbs", "geo", "year"], columns="size_emp",
                          values=col, aggfunc="first", dropna=False)
    for s in SBS_SIZES:
        if s not in x:
            x[s] = float("nan")
    h = pd.DataFrame(index=x.index)
    h["10-49"] = x["10-19"] + x["20-49"]
    h["50-249"] = x["50-249"]
    h["GE250"] = x["GE250"]
    h["GE10"] = h[HARM].sum(axis=1, min_count=3)
    return h


def coverage_loss(cells):
    c = cells[cells.geo.isin(MS)]
    rows = []
    for ind, g in c.groupby("indic_sbs"):
        n = len(g)
        rows.append(dict(indicator=ind, cells=n,
                         lost_subtractive=g.subtractive_strict.isna().sum(),
                         lost_additive=g.additive_strict.isna().sum(),
                         lost_combined=g.combined_strict.isna().sum(),
                         pct_lost_subtractive=round(100 * g.subtractive_strict.isna().mean(), 1),
                         pct_lost_additive=round(100 * g.additive_strict.isna().mean(), 1),
                         pct_lost_combined=round(100 * g.combined_strict.isna().mean(), 1),
                         methods_compared=g.methods_diff.notna().sum(),
                         methods_identical=(g.methods_diff == 0).sum(),
                         methods_max_abs_diff=g.methods_diff.abs().max()))
    return pd.DataFrame(rows)


# ------------------------------------------------------------------ 4. tests
def test_a_size(ai, N, label):
    P = ai.pivot_table(index=["geo", "year"], columns="size", values="p")
    rows = []
    for (g, y), p in P.iterrows():
        if g not in MS or y not in YEARS:
            continue
        key = ("ENT_NR", g, y)
        n = N.loc[key] if key in N.index else pd.Series(dtype=float)
        ok = all(pd.notna(n.get(s)) and pd.notna(p.get(s)) for s in HARM)
        rb = sum(p[s] * n[s] for s in HARM) / sum(n[s] for s in HARM) if ok else float("nan")
        rows.append(dict(method=label, geo=g, year=y, published=p.get("GE10"),
                         rebuilt=round(rb, 3), gap_pp=round(rb - p.get("GE10"), 3) if ok else float("nan")))
    return pd.DataFrame(rows)


def test_a_sector(ai_nace, sbs_inc):
    N = sbs_inc[sbs_inc.indic_sbs == "ENT_NR"].groupby(["geo", "year", "nace_r2"])["v"].sum(min_count=1)
    P = ai_nace.set_index(["geo", "year", "nace_r2"])["v"]
    rows = []
    for g in MS:
        for y in YEARS:
            pub = P.get((g, y, "C10-S951_X_K"))
            pairs = [(P.get((g, y, k)), N.get((g, y, k))) for k in INCL]
            used = [(p, n) for p, n in pairs if pd.notna(p) and pd.notna(n)]
            all_n = sum(n for _, n in pairs if pd.notna(n))
            rb = sum(p * n for p, n in used) / sum(n for _, n in used) if used else float("nan")
            rows.append(dict(geo=g, year=y, published=pub, rebuilt=round(rb, 3),
                             gap_pp=round(rb - pub, 3), sectors_used=len(used),
                             strict_ok=len(used) == len(INCL),
                             enterprise_coverage=round(sum(n for _, n in used) / all_n, 3) if all_n else float("nan")))
    return pd.DataFrame(rows)


def test_b(ai, harm_by_method, emp_harm):
    rows = []
    for y in YEARS:
        for size in HARM + ["GE10"]:
            pub = ai[(ai.geo == EU) & (ai.year == y) & (ai["size"] == size)]["p"]
            pub = pub.iloc[0] if len(pub) else float("nan")
            p = ai[(ai.geo.isin(MS)) & (ai.year == y) & (ai["size"] == size)].set_index("geo")["p"]
            variants = [(m, "enterprises", h) for m, h in harm_by_method.items()] + \
                       [("lenient", "persons employed", emp_harm)]
            for method, weight, h in variants:
                ind = "ENT_NR" if weight == "enterprises" else "EMP_NR"
                w = h.xs((ind, y), level=["indic_sbs", "year"])[size]
                both = pd.concat([p.rename("p"), w.rename("w")], axis=1).dropna()
                rb = (both.p * both.w).sum() / both.w.sum() if len(both) else float("nan")
                rows.append(dict(year=y, size=size, method=method, weights=weight,
                                 published=pub, rebuilt=rb, gap_pp=rb - pub,
                                 countries=len(both),
                                 missing=", ".join(sorted(set(MS) - set(both.index)))))
    return pd.DataFrame(rows)


def share_bounds(p, lo, hi):
    """Smallest and largest weighted mean of p when each weight can take any
    value in [lo, hi]. The extremes put the largest weights on the lowest (or
    highest) rates, so it is enough to try every split of the sorted rates."""
    d = pd.concat([p.rename("p"), lo.rename("lo"), hi.rename("hi")], axis=1).dropna().sort_values("p")
    P, L, U = d.p.values, d.lo.values, d.hi.values
    mn, mx = float("inf"), float("-inf")
    for k in range(len(d) + 1):
        w1 = list(U[:k]) + list(L[k:])
        w2 = list(L[:k]) + list(U[k:])
        mn = min(mn, sum(a * b for a, b in zip(w1, P)) / sum(w1))
        mx = max(mx, sum(a * b for a, b in zip(w2, P)) / sum(w2))
    return mn, mx, len(d)


def test_b_bounds(ai, lo_h, hi_h):
    rows = []
    for y in YEARS:
        for size in HARM + ["GE10"]:
            pub = ai[(ai.geo == EU) & (ai.year == y) & (ai["size"] == size)]["p"]
            pub = pub.iloc[0] if len(pub) else float("nan")
            p = ai[(ai.geo.isin(MS)) & (ai.year == y) & (ai["size"] == size)].set_index("geo")["p"]
            lo = lo_h.xs(("ENT_NR", y), level=["indic_sbs", "year"])[size]
            hi = hi_h.xs(("ENT_NR", y), level=["indic_sbs", "year"])[size]
            mn, mx, n = share_bounds(p, lo, hi)
            rows.append(dict(year=y, size=size, published=pub, lowest_share=mn, highest_share=mx,
                             countries=n, eu_count_low=lo[lo.index.isin(MS)].sum(),
                             eu_count_high=hi[hi.index.isin(MS)].sum()))
    return pd.DataFrame(rows)


def test_c(rp, N):
    rp = rp[(rp.ACTIVITY == "C10TS951XK") & rp.YEAR.astype(str).isin(YEARS)].copy()
    rp["size"] = rp.SIZEENT.map({"E10T49": "10-49", "E50T249": "50-249",
                                 "EGE250": "GE250", "EGE10": "GE10"})
    rp = rp.dropna(subset=["size"])
    rp["year"] = rp.YEAR.astype(str)
    rp["survey_pop"] = pd.to_numeric(rp.VALUE, errors="coerce") * 1000
    rp["geo"] = rp.COUNTRY
    s = N.xs("ENT_NR", level="indic_sbs").stack().rename("sbs_aligned").reset_index()
    s.columns = ["geo", "year", "size", "sbs_aligned"]
    g = s[s.geo.isin(MS)].groupby(["year", "size"])
    eu = g["sbs_aligned"].sum(min_count=1).reset_index()
    eu["countries"] = g["sbs_aligned"].count().values
    eu["geo"] = EU
    s = pd.concat([s[s.geo.isin(MS)], eu])
    c = rp[["geo", "year", "size", "survey_pop", "FLAGS"]].merge(s, on=["geo", "year", "size"])
    # EU comparison only fair over the same countries: rescale is not possible,
    # so the number of countries summed is reported alongside.
    c["diff_pct"] = (100 * (c.sbs_aligned - c.survey_pop) / c.survey_pop).round(2)
    # Like-for-like EU comparison: both sums over the countries with both values
    m = c[c.geo.isin(MS)].dropna(subset=["survey_pop", "sbs_aligned"])
    mm = m.groupby(["year", "size"]).agg(survey_pop=("survey_pop", "sum"),
                                         sbs_aligned=("sbs_aligned", "sum"),
                                         countries=("geo", "count")).reset_index()
    mm["geo"] = "EU_matched"
    mm["diff_pct"] = (100 * (mm.sbs_aligned - mm.survey_pop) / mm.survey_pop).round(2)
    return pd.concat([c, mm], ignore_index=True)


# ------------------------------------------------------------------ 5. indicators
def indicators(ai, N, E):
    rows = []
    for (g, y), grp in ai[ai.geo.isin(MS) & ai.year.isin(YEARS)].groupby(["geo", "year"]):
        p = grp.set_index("size")["p"]
        n = N.loc[("ENT_NR", g, y)] if ("ENT_NR", g, y) in N.index else None
        e = E.loc[("EMP_NR", g, y)] if ("EMP_NR", g, y) in E.index else None
        r = dict(geo=g, year=y, ai_share_pub=p.get("GE10"))
        if n is not None:
            for s in HARM + ["GE10"]:
                r[f"ai_users_{s}"] = round(p.get(s) / 100 * n[s]) if pd.notna(n[s]) and pd.notna(p.get(s)) else None
            r["aligned_enterprises_GE10"] = n["GE10"]
        if e is not None and e[HARM].notna().all():
            r["ai_emp_weighted"] = round(sum(p[s] * e[s] for s in HARM) / e[HARM].sum(), 2)
            r["emp_minus_ent_pp"] = round(r["ai_emp_weighted"] - p.get("GE10"), 2)
        rows.append(r)
    return pd.DataFrame(rows)


# ------------------------------------------------------------------ main
def summarise(r):
    L = []
    L.append("NTTS 2027 analysis summary")
    L.append(f"Run: {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC\n")
    L.append("SDMX constraint comparison")
    for _, x in r["sdmx"].iterrows():
        L.append(f"  {x.dimension:<12} shared {x.shared:>4}  ICT only {x.ict_only:>4}  SBS only {x.sbs_only:>4}")
    L.append(f"  checks: {r['sdmx_checks']}\n")
    L.append("RQ1 Coverage loss (27 countries x 3 years x 4 sizes)")
    for _, x in r["loss"].iterrows():
        L.append(f"  {x.indicator}: lost subtractive {x.pct_lost_subtractive}%, additive {x.pct_lost_additive}%, "
                 f"combined {x.pct_lost_combined}%; methods identical in {x.methods_identical}/{x.methods_compared}, max diff {x.methods_max_abs_diff}")
    L.append("")
    L.append("RQ2 Test A by size")
    for m, d in r["test_a_size"].groupby("method"):
        o = d.dropna(subset=["gap_pp"])
        L.append(f"  {m:<16} {len(o)}/{len(d)} country-years; mean |gap| {o.gap_pp.abs().mean():.2f} pp; "
                 f"max {o.gap_pp.abs().max():.2f}; within {TOL} pp: {(o.gap_pp.abs() <= TOL).sum()}")
    s = r["test_a_sector"]
    L.append(f"  by sector (lenient): {s.gap_pp.notna().sum()}/{len(s)}; median |gap| {s.gap_pp.abs().median():.2f}; "
             f"mean {s.gap_pp.abs().mean():.2f}; within {TOL}: {(s.gap_pp.abs() <= TOL).sum()}; strict-complete {s.strict_ok.sum()}")
    L.append("\nRQ2 Test B, EU27, 10+")
    b = r["test_b"][r["test_b"]["size"] == "GE10"]
    for _, x in b.iterrows():
        L.append(f"  {x.year} {x.method:<18} {x.weights:<17} published {x.published:6.2f} rebuilt {x.rebuilt:7.2f} gap {x.gap_pp:+6.2f} pp ({x.countries}/27)")
    L.append("\nRQ2 Test C, survey population vs aligned SBS, 10+")
    c = r["test_c"][r["test_c"]["size"] == "GE10"]
    for _, x in c[c.geo == EU].iterrows():
        L.append(f"  EU27 {x.year}: survey {x.survey_pop:,.0f}  SBS {x.sbs_aligned:,.0f} ({x.countries:.0f}/27 countries)  diff {x.diff_pct:+.1f}%")
    for _, x in c[c.geo == "EU_matched"].iterrows():
        L.append(f"  Same countries {x.year}: survey {x.survey_pop:,.0f}  SBS {x.sbs_aligned:,.0f} ({x.countries:.0f} countries)  diff {x.diff_pct:+.1f}%")
    cm = c[c.geo.isin(MS)]   # member states only (excludes EU27 and EU_matched rows)
    L.append(f"  countries: median {cm.diff_pct.median():+.1f}%, within 5%: {(cm.diff_pct.abs() <= 5).sum()}/{cm.diff_pct.notna().sum()}")
    L.append("  largest: " + ", ".join(f"{x.geo} {x.year} {x.diff_pct:+.0f}%" for _, x in
                                      cm.reindex(cm.diff_pct.abs().sort_values(ascending=False).index).head(6).iterrows()))
    L.append("\nRQ3 Derived indicators")
    ind = r["indicators"]
    for y in YEARS:
        d = ind[ind.year == y]
        L.append(f"  {y}: estimated AI-using enterprises (10+, {d['ai_users_GE10'].notna().sum()}/27 countries): {d['ai_users_GE10'].sum():,.0f}; "
                 f"employment-weighted minus headline (median): {d['emp_minus_ent_pp'].median():+.2f} pp")
    return "\n".join(L)


def main():
    OUT.mkdir(exist_ok=True)
    PROC.mkdir(exist_ok=True)
    paths, inputs, sbs, sbs_tot, sbs_inc, ai, ai_nace, rp = load_all()

    sdmx, checks = sdmx_comparison(paths)
    cells, hidden = rebuild(sbs, sbs_inc, sbs_tot)
    loss = coverage_loss(cells)

    H = {m: harmonise(cells, m) for m in ["lenient", "subtractive_strict", "combined_strict", "lower_valid", "upper", "upper_valid"]}
    ta = pd.concat([test_a_size(ai, H["lenient"], "lenient"),
                    test_a_size(ai, H["combined_strict"], "complete only")])
    ts = test_a_sector(ai_nace, sbs_inc)
    tb = test_b(ai, {"lenient": H["lenient"], "complete only": H["combined_strict"],
                     "bounds: smallest counts": H["lower_valid"], "bounds: largest counts": H["upper_valid"]}, H["lenient"])
    tbb = test_b_bounds(ai, H["lower_valid"], H["upper_valid"])
    tc = test_c(rp, H["lenient"])
    ind = indicators(ai, H["lenient"], H["lenient"])

    results = dict(sdmx=sdmx, sdmx_checks=checks, loss=loss, test_a_size=ta,
                   test_a_sector=ts, test_b=tb, test_c=tc, indicators=ind)
    summary = summarise(results)

    cells.to_csv(PROC / "aligned_cells.csv", index=False)
    with pd.ExcelWriter(OUT / "ntts_results.xlsx") as xw:
        pd.DataFrame({"summary": summary.splitlines()}).to_excel(xw, sheet_name="summary", index=False)
        sdmx.to_excel(xw, sheet_name="sdmx_codes", index=False)
        loss.to_excel(xw, sheet_name="RQ1_coverage_loss", index=False)
        hidden.to_excel(xw, sheet_name="RQ1_hidden_cells", index=False)
        ta.to_excel(xw, sheet_name="RQ2_testA_size", index=False)
        ts.to_excel(xw, sheet_name="RQ2_testA_sector", index=False)
        tb.to_excel(xw, sheet_name="RQ2_testB_EU27", index=False)
        tbb.to_excel(xw, sheet_name="RQ2_testB_bounds", index=False)
        tc.to_excel(xw, sheet_name="RQ2_testC_population", index=False)
        ind.to_excel(xw, sheet_name="RQ3_indicators", index=False)
    (OUT / "summary.txt").write_text(summary, encoding="utf-8")
    (OUT / "run_info.json").write_text(json.dumps(
        {"run_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
         "pandas": pd.__version__, "inputs": inputs}, indent=2), encoding="utf-8")
    print(summary)
    print(f"\nResults saved in {OUT}")


if __name__ == "__main__":
    main()
