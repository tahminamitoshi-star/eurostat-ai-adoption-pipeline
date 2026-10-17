"""
NTTS 2027: figure and tables for the abstract.

Reads 05_outputs/ntts_results.xlsx (made by ntts_analysis.py) and
02_data/processed/aligned_cells.csv, and writes:
  05_outputs/figure1_testC_by_country.png   (300 dpi, for Word)
  05_outputs/table1_testB_eu27.csv
  05_outputs/table2_coverage_loss.csv
  05_outputs/key_numbers.txt               (every number quoted in the text)

Run after ntts_analysis.py:  py 03_code/ntts_figures_tables.py
Needs: pandas, openpyxl, matplotlib
"""

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "05_outputs"
RES = OUT / "ntts_results.xlsx"
YEARS = ["2021", "2023", "2024"]
MS = ["BE", "BG", "CZ", "DK", "DE", "EE", "IE", "EL", "ES", "FR", "HR", "IT",
      "CY", "LV", "LT", "LU", "HU", "MT", "NL", "AT", "PL", "PT", "RO", "SI",
      "SK", "FI", "SE"]

# Validated categorical slots 1-3 (blue, orange, aqua) + marker shapes,
# so years stay distinguishable in grayscale print.
STYLE = {"2021": ("#2a78d6", "o"), "2023": ("#eb6834", "s"), "2024": ("#1baf7a", "^")}
INK, MUTED, GRID = "#0b0b0b", "#52514e", "#e4e3df"


def read(sheet):
    return pd.read_excel(RES, sheet_name=sheet, dtype={"year": str})


def figure1(tc):
    d = tc[(tc["size"] == "GE10") & (tc.geo.isin(MS))].copy()
    d["year"] = d["year"].astype(str)
    w = d.pivot(index="geo", columns="year", values="diff_pct")
    w = w.dropna(how="all")   # BE: survey reference population withheld (flag u)
    order = w["2024"].fillna(w.mean(axis=1)).sort_values().index
    w = w.loc[order]

    plt.rcParams.update({"font.family": "Arial", "font.size": 8})
    fig, ax = plt.subplots(figsize=(6.3, 4.6), dpi=300)
    ax.axvspan(-5, 5, color=GRID, alpha=0.6, lw=0, zorder=0)
    ax.axvline(0, color=MUTED, lw=0.8, zorder=1)
    y = range(len(w))
    for yr in YEARS:
        c, m = STYLE[yr]
        ax.scatter(w[yr], list(y), s=22, marker=m, color=c, edgecolor="white",
                   linewidth=0.6, label=yr, zorder=3)
    ax.set_yticks(list(y))
    ax.set_yticklabels(w.index, color=INK)
    ax.set_xlabel("Aligned SBS enterprise count minus survey reference population (% of survey population)",
                  color=INK)
    ax.tick_params(colors=MUTED, length=0)
    for s in ["top", "right", "left"]:
        ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color(MUTED)
    ax.grid(axis="x", color=GRID, lw=0.6, zorder=0)
    ax.text(0, len(w) + 0.2, "within ±5%", ha="center", va="bottom", fontsize=7, color=MUTED)
    ax.legend(title="Year", frameon=False, loc="lower right", fontsize=7, title_fontsize=7)
    ax.set_ylim(-0.8, len(w) + 0.8)
    fig.tight_layout()
    fig.savefig(OUT / "figure1_testC_by_country.png", dpi=300)
    plt.close(fig)
    return w


def table1(tb, tbb):
    bb = tbb[tbb["size"] == "GE10"].copy()
    bb["year"] = bb["year"].astype(str)
    bb = bb.set_index("year")
    t = tb[tb["size"] == "GE10"].copy()
    t["year"] = t["year"].astype(str)
    rows = []
    for y in YEARS:
        g = t[t.year == y].set_index(["method", "weights"])
        pick = lambda m, wgt="enterprises": g.loc[(m, wgt)]
        len_ = pick("lenient")
        co = pick("complete only")
        em = pick("lenient", "persons employed")
        rows.append({
            "Year": y,
            "Published EU27 share (%)": round(len_.published, 2),
            "Rebuilt, lenient (%)": round(len_.rebuilt, 2),
            "Gap, lenient (pp)": round(len_.gap_pp, 2),
            "Countries, lenient": int(len_.countries),
            "Range under bounds (%)": f"{bb.loc[y, 'lowest_share']:.3f} to {bb.loc[y, 'highest_share']:.3f}",
            "Rebuilt, complete countries only (%)": round(co.rebuilt, 2),
            "Gap, complete only (pp)": round(co.gap_pp, 2),
            "Countries, complete only": int(co.countries),
            "Rebuilt, employment weights (%)": round(em.rebuilt, 2),
        })
    df = pd.DataFrame(rows)
    df.to_csv(OUT / "table1_testB_eu27.csv", index=False)
    return df


def table2(loss):
    df = loss.rename(columns={
        "indicator": "Indicator", "cells": "Cells",
        "pct_lost_subtractive": "Lost, subtractive (%)",
        "pct_lost_additive": "Lost, additive (%)",
        "pct_lost_combined": "Lost, either method (%)",
        "methods_compared": "Cells where both methods work",
        "methods_identical": "Identical results",
        "methods_max_abs_diff": "Largest difference"})
    df.to_csv(OUT / "table2_coverage_loss.csv", index=False)
    return df


def key_numbers(t1, t2, w, ta, ts, tc, ind, hidden):
    L = ["KEY NUMBERS FOR THE ABSTRACT (all from 05_outputs/ntts_results.xlsx)", ""]
    L.append("RQ1 coverage loss")
    for _, r in t2.iterrows():
        L.append(f"  {r.Indicator}: {r['Lost, subtractive (%)']}% subtractive, {r['Lost, additive (%)']}% additive, "
                 f"{r['Lost, either method (%)']}% either; methods identical in {r['Identical results']}/"
                 f"{r['Cells where both methods work']} cells, largest difference {r['Largest difference']}")
    ent_hidden = hidden[hidden.indic_sbs == "ENT_NR"]
    ent_hidden = ent_hidden[ent_hidden.geo.isin(MS)]
    bounded = ent_hidden.remainder.notna()
    exact = (ent_hidden.remainder == 0).sum()
    unb = ent_hidden[~bounded]
    L.append(f"  Hidden enterprise cells in removed sectors: {len(ent_hidden)}; bounded by sector total {bounded.sum()} "
             f"(of which determined exactly, value 0: {exact}); median upper bound "
             f"{ent_hidden.remainder.median():.0f} enterprises")
    L.append(f"  Not bounded by sector total: {len(unb)} ("
             + ", ".join(f"{g} {n} {y}" for (g, n), d in unb.groupby(["geo", "nace_r2"]) for y in ['/'.join(map(str, sorted(d.year.unique())))])
             + "); lower bound for these from the included sectors instead")
    L.append("")
    L.append("RQ2 Test A")
    for m, d in ta.groupby("method"):
        o = d.dropna(subset=["gap_pp"])
        L.append(f"  size-based, {m}: {len(o)}/81; mean |gap| {o.gap_pp.abs().mean():.2f} pp; "
                 f"max {o.gap_pp.abs().max():.2f}; within 0.5 pp {(o.gap_pp.abs() <= 0.5).sum()}")
    L.append(f"  sector-based, lenient: {ts.gap_pp.notna().sum()}/81; median |gap| {ts.gap_pp.abs().median():.2f}; "
             f"mean {ts.gap_pp.abs().mean():.2f}; within 0.5 pp {(ts.gap_pp.abs() <= 0.5).sum()}")
    dk = ts[ts.geo == "DK"][["year", "gap_pp"]]
    L.append("  Denmark sector-based gaps: " + ", ".join(f"{r.year} {r.gap_pp:+.2f}" for _, r in dk.iterrows()))
    L.append("")
    L.append("RQ2 Test B (Table 1)")
    for _, r in t1.iterrows():
        L.append("  " + "; ".join(f"{k}: {v}" for k, v in r.items()))
    L.append("")
    L.append("RQ2 Test C")
    eu = tc[(tc.geo == "EU27_2020") & (tc["size"] == "GE10")]
    for _, r in eu.iterrows():
        L.append(f"  EU27 {r.year}: survey {r.survey_pop:,.0f}; SBS {r.sbs_aligned:,.0f} ({int(r.countries)}/27); {r.diff_pct:+.1f}%")
    em = tc[(tc.geo == "EU_matched") & (tc["size"] == "GE10")]
    for _, r in em.iterrows():
        L.append(f"  Same countries {r.year}: survey {r.survey_pop:,.0f}; SBS {r.sbs_aligned:,.0f} ({int(r.countries)} countries); {r.diff_pct:+.1f}%")
    c = tc[(tc.geo.isin(MS)) & (tc["size"] == "GE10")]
    L.append(f"  countries: median {c.diff_pct.median():+.1f}%; within 5%: {(c.diff_pct.abs() <= 5).sum()}/{c.diff_pct.notna().sum()}")
    for s in ["10-49", "50-249", "GE250"]:
        x = tc[(tc.geo.isin(MS)) & (tc["size"] == s)].diff_pct
        L.append(f"  size {s}: median {x.median():+.1f}%")
    L.append("  per country (2021, 2023, 2024): " + "; ".join(
        f"{g} " + "/".join("" if pd.isna(v) else f"{v:+.0f}" for v in w.loc[g, YEARS]) for g in w.index[::-1][:8]))
    L.append("")
    L.append("  missing from Test C: " + ", ".join(sorted(set(MS) - set(w.index))) + " (survey reference population withheld, flag u)")
    L.append("")
    L.append("RQ3 derived indicators")
    for y in YEARS:
        d = ind[ind.year.astype(str) == y]
        L.append(f"  {y}: AI-using enterprises (10+) {d['ai_users_GE10'].sum():,.0f} "
                 f"({d['ai_users_GE10'].notna().sum()}/27 countries); employment-weighted minus headline: "
                 f"median {d['emp_minus_ent_pp'].median():+.2f} pp, range {d['emp_minus_ent_pp'].min():+.1f} to "
                 f"{d['emp_minus_ent_pp'].max():+.1f} ({d['emp_minus_ent_pp'].notna().sum()} countries)")
    (OUT / "key_numbers.txt").write_text("\n".join(L), encoding="utf-8")
    return "\n".join(L)


def table3_coverage_matrix():
    """Source compatibility table. Codes come from the SDMX constraints and data files;
    population definitions come from the Eurostat metadata pages (isoc_e_esms, sbs_esms)."""
    import xml.etree.ElementTree as ET
    meta = ROOT / "02_data" / "raw" / "metadata"
    def codes(name):
        p = meta / name
        if not p.exists():
            p = meta / (name + ".xml")
        ns = "{http://www.sdmx.org/resources/sdmxml/schemas/v3_0/structure}"
        r = ET.parse(p).getroot()
        return {kv.get("id"): [v.text for v in kv.findall(ns + "Value")] for kv in r.iter(ns + "KeyValue")}
    a = codes("isoc_eb_ai_constraint_20261010.xml")
    s = codes("sbs_sc_ovw_constraint_20261010.xml")
    rows = [
        {"Source": "ICT usage survey, AI by size (isoc_eb_ai)",
         "Classification": "NACE Rev. 2",
         "Activity codes": ", ".join(a["nace_r2"]) + " (one aggregate: sections C to N except K, plus 95.1)",
         "Size classes (persons employed)": ", ".join(x for x in a["size_emp"] if x in ["10-49", "50-249", "GE250", "GE10"]),
         "Population and unit": "Enterprises, 10+ employees and self-employed; survey estimates (% of enterprises)",
         "Years used": "2021, 2023, 2024"},
        {"Source": "ICT usage survey, AI by sector (isoc_eb_ain2)",
         "Classification": "NACE Rev. 2",
         "Activity codes": "C, D, E, F, G, H, I, J, L, M, N, S951 (and the aggregate)",
         "Size classes (persons employed)": "GE10 only",
         "Population and unit": "As above",
         "Years used": "2021, 2023, 2024"},
        {"Source": "Structural business statistics (sbs_sc_ovw)",
         "Classification": "NACE Rev. 2",
         "Activity codes": f"{len(s['nace_r2'])} codes: sections B to N, P to R, divisions S95 and S96, their subdivisions and the aggregate B-S_X_O_S94; no C10-S951_X_K aggregate",
         "Size classes (persons employed)": ", ".join(x for x in s["size_emp"] if x in ["TOTAL", "0-9", "10-19", "20-49", "50-249", "GE250"]),
         "Population and unit": "All active enterprises; register-based counts (enterprises, persons employed)",
         "Years used": "2021, 2023, 2024 (2022 also published)"},
        {"Source": "ICT survey reference population (CircaBC, 2009-2025)",
         "Classification": "NACE Rev. 2",
         "Activity codes": "C10TS951XK (survey coverage)",
         "Size classes (persons employed)": "E10T49, E50T249, EGE250, EGE10",
         "Population and unit": "Survey frame population from national business registers (thousand enterprises)",
         "Years used": "2021, 2023, 2024"},
    ]
    df = pd.DataFrame(rows)
    df.to_csv(OUT / "table3_coverage_matrix.csv", index=False)
    return df


def table4_ai_users(tc, ind):
    """AI-using enterprises (10+) under two denominators."""
    g = tc[(tc["size"] == "GE10") & (tc.geo.isin(MS))][["geo", "year", "survey_pop", "sbs_aligned"]].copy()
    g["year"] = g["year"].astype(str)
    i = ind[["geo", "year", "ai_share_pub"]].copy()
    i["year"] = i["year"].astype(str)
    m = i.merge(g, on=["geo", "year"]).dropna()
    eu = tc[(tc.geo == "EU27_2020") & (tc["size"] == "GE10")].copy()
    eu["year"] = eu["year"].astype(str)
    eu_share = {"2021": None, "2023": None, "2024": None}
    rows = []
    for y in YEARS:
        d = m[m.year == y]
        e = eu[eu.year == y].iloc[0]
        rows.append({"Year": y,
                     "Countries with both denominators": len(d),
                     "AI users, SBS denominator": round((d.ai_share_pub / 100 * d.sbs_aligned).sum()),
                     "AI users, survey denominator": round((d.ai_share_pub / 100 * d.survey_pop).sum()),
                     "EU27 survey population": round(e.survey_pop)})
    df = pd.DataFrame(rows)
    df.to_csv(OUT / "table4_ai_users_denominators.csv", index=False)
    return df


def main():
    tc = read("RQ2_testC_population")
    tb = read("RQ2_testB_EU27")
    tbb = read("RQ2_testB_bounds")
    loss = read("RQ1_coverage_loss")
    ta = read("RQ2_testA_size")
    ts = read("RQ2_testA_sector")
    ind = read("RQ3_indicators")
    hidden = read("RQ1_hidden_cells")
    w = figure1(tc)
    t1 = table1(tb, tbb)
    t2 = table2(loss)
    t3 = table3_coverage_matrix()
    t4 = table4_ai_users(tc, ind)
    txt = key_numbers(t1, t2, w, ta, ts, tc, ind, hidden)
    eu_share = {r.Year: r["Published EU27 share (%)"] for _, r in t1.iterrows()}
    extra = ["", "RQ3 AI-using enterprises under two denominators (same countries)"]
    for _, r in t4.iterrows():
        extra.append(f"  {r.Year}: SBS denominator {r['AI users, SBS denominator']:,}; survey denominator "
                     f"{r['AI users, survey denominator']:,} ({r['Countries with both denominators']} countries); "
                     f"EU level: {eu_share[r.Year]}% x {r['EU27 survey population']:,} = "
                     f"{round(eu_share[r.Year] / 100 * r['EU27 survey population']):,}")
    extra += ["", "RQ1 denominators: 324 cells per indicator = 27 countries x 3 years x 4 SBS size classes.",
              "  Raw SBS file: 566 of 5,376 values empty; 560 flagged confidential (C), 6 empty without flag.",
              "  Bounds are conservative: each hidden cell may take the whole sector remainder.",
              "  EU27 bounds (Table 1) let every country's count vary between its lower and upper bound at once:"]
    for _, r in tbb[tbb["size"] == "GE10"].iterrows():
        extra.append(f"  {r.year}: EU share {r.lowest_share:.3f} to {r.highest_share:.3f}% ({int(r.countries)} countries); "
                     f"EU count {r.eu_count_low:,.0f} to {r.eu_count_high:,.0f}")
    txt = txt + "\n" + "\n".join(extra)
    (OUT / "key_numbers.txt").write_text(txt, encoding="utf-8")
    print(txt)
    print(f"\nSaved figure and tables in {OUT}")


if __name__ == "__main__":
    main()
