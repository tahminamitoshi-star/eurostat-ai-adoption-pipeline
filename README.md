# Eurostat AI adoption pipeline

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.24804598.svg)](https://doi.org/10.5281/zenodo.24804598)

Reproducible integration of two Eurostat business statistics sources, the **ICT usage in enterprises survey** and **Structural Business Statistics (SBS)**, to measure enterprise AI adoption in the EU.

Eurostat publishes the *share* of enterprises that use AI, but not the *number*. To get the number, you need a matching count of enterprises from SBS. The two sources differ in sector coverage (NACE Rev. 2), size classes and confidential cells. This pipeline aligns them for 27 EU countries in 2021, 2023 and 2024, tests whether the alignment holds, and estimates how many enterprises use AI.

**Author:** Tahmina Zaman Mitoshi, University of Warsaw ([ORCID](https://orcid.org/0009-0000-9928-7774))
**Paper:** Extended abstract accepted at NTTS 2027 (Eurostat New Techniques and Technologies for Statistics, Brussels, 16–18 March 2027).
**Archived code and data:** Zenodo, [doi.org/10.5281/zenodo.24804598](https://doi.org/10.5281/zenodo.24804598)

## Main results

| | 2021 | 2023 | 2024 |
|---|---|---|---|
| Published EU27 AI adoption rate, 10+ employees (%) | 7.65 | 8.06 | 13.48 |
| Rebuilt from aligned country data (%) | 7.84 | 8.18 | 13.63 |
| Gap (percentage points) | +0.19 | +0.12 | +0.15 |
| Countries used | 26 | 27 | 27 |
| Estimated AI-using enterprises, 10+ | 123,882 | 134,456 | 224,923 |

- Removing sectors that the ICT survey does not cover loses 24% of enterprise-count cells and 51% of employment cells to confidentiality, even when two alignment methods are combined.
- Upper and lower bounds for the confidential cells move the rebuilt EU27 rate by less than 0.006 percentage points.
- The choice of denominator (SBS register counts or the survey's own reference population) changes the estimated number of AI-using enterprises by 6–11%.
- Weighting by persons employed instead of enterprises raises country AI adoption rates by a median of 9.7 (2021) to 13.2 (2024) percentage points, since larger firms adopt AI more often.

Full results: [`05_outputs/key_numbers.txt`](05_outputs/key_numbers.txt) and [`05_outputs/ntts_results.xlsx`](05_outputs/ntts_results.xlsx).

![Survey population vs aligned SBS count by country](05_outputs/figure1_testC_by_country.png)

## How to run

Requires Python 3.10 or newer.

```bash
pip install -r requirements.txt
python 03_code/ntts_analysis.py         # alignment, tests, indicators -> 05_outputs/
python 03_code/ntts_figures_tables.py   # figure and tables -> 05_outputs/
```

Both scripts read only the raw files in `02_data/raw` and never change them. Results were reproduced with pandas 3.0.6 and pandas 2.3.3.

## Method in brief

1. **SDMX check.** Compares the SDMX 3.0 data constraints of both datasets to list shared and missing codes for size, sector, country and year.
2. **Sector alignment.** Rebuilds the SBS count for the ICT survey's coverage (NACE sections C to N except K, plus 95.1) two ways: subtracting excluded sectors from the business economy total, and adding up included sectors.
3. **Bounds for confidential cells.** A hidden cell lies between 0 and what the sector's 10+ total leaves after the published size classes. This gives lower and upper bounds for every aligned count.
4. **Size alignment.** Sums SBS classes 10–19 and 20–49 into the survey's 10–49 class.
5. **Three tests.**
   - *Test A:* rebuild each country's 10+ AI rate from its size-class or sector rates.
   - *Test B:* rebuild the published EU27 rate from 27 country rates weighted by aligned counts.
   - *Test C:* compare aligned SBS counts with the survey's reference population.
6. **Indicators.** Number of AI-using enterprises and employment-weighted AI adoption rates.

Match tolerance is 0.5 percentage points, set before the analysis.

## Repository structure

```
02_data/raw/            Eurostat downloads, unchanged (CSV, SDMX 3.0 API, 10 Oct 2026)
02_data/raw/metadata/   SDMX data constraints and ICT survey reference population
02_data/processed/      created by the analysis script
03_code/                ntts_analysis.py, ntts_figures_tables.py
05_outputs/             results workbook, tables, figure, summary, run_info.json
docs/                   research log: decisions, downloads, variables, metadata and data checks, literature searches
```

`05_outputs/run_info.json` records the SHA-256 hash of every input file. `docs/download_log.csv` has the exact API query for each download, so you can fetch the data again from Eurostat.

## Data sources

- Eurostat, *Artificial intelligence by size class of enterprise* (`isoc_eb_ai`)
- Eurostat, *Artificial intelligence by NACE Rev. 2 activity* (`isoc_eb_ain2`)
- Eurostat, *Enterprise statistics by size class and NACE Rev. 2 activity* (`sbs_sc_ovw`)
- Eurostat, ICT usage in enterprises survey, reference population 2009–2025 (CircaBC)

Data © European Union, Eurostat. Reused under the Commission's reuse policy (Decision 2011/833/EU), with the source acknowledged.

## License

Code: MIT License (see `LICENSE`). Data: see Data sources.
