# Official statistics retrieval workflows

This category contains 12 browser workflows on public statistical portals: national statistical offices, central-bank and international-organization data services, and federal survey programs. In each one the agent must start the download of one precisely specified statistical product.

The near-misses on these portals are statistical, not cosmetic. The same page or menu offers alternatives that a careless analyst would accept:
- a seasonally adjusted series beside its unadjusted twin;
- an index level beside its year-over-year rate;
- one survey cycle beside the adjacent or combined cycles;
- person records beside housing-unit records;
- 1-year estimates beside 5-year estimates;
- the full dataset beside the subset currently on screen;
- this year's edition of a table beside last year's.

Getting the file right requires reading the product definition, not just matching a keyword.

| Workflow | Target artifact | Key near-misses excluded |
|---|---|---|
| `fred_cpi_yoy_annual_csv` | FRED `CPIAUCSL` edited to Percent Change from Year Ago, Annual, Average aggregation, CSV (`transformation=pc1`, `fq=Annual`, `fam=avg`) | Unadjusted `CPIAUCNS`, index level (`lin`), month-over-month change (`pch`), monthly/quarterly frequency, End of Period aggregation, Excel |
| `ons_cpih_annual_rate_csv` | ONS CPIH annual rate, series `L55O` in dataset `MM23`, CSV | CPIH index level (`L522`), CPI annual rate (`D7G7`), other CPIH series, `.xls` |
| `nces_digest_2023_table_302_10_xlsx` | NCES Digest of Education Statistics 2023 edition, Table 302.10, Excel | Same table in the 2022 edition (`d22`), Table 302.20, HTML table page |
| `nhanes_2017_2018_demographics_xpt` | NHANES 2017–2018 Demographic Variables and Sample Weights `DEMO_J.xpt` | 2015–2016 `DEMO_I`, 2017–March 2020 pre-pandemic `P_DEMO` (same folder), 2021–2023 `DEMO_L`, documentation page |
| `owid_life_expectancy_full_data` | Our World in Data life-expectancy chart, full data (`csvType=full`) | Displayed-data download (`csvType=filtered`), other life-expectancy charts, image export |
| `eia_weekly_regular_gasoline_xls` | EIA weekly U.S. regular all-formulations retail gasoline price (`EMM_EPMR_PTE_NUS_DPGw.xls`) | Monthly/annual frequency, midgrade/premium/all grades, diesel, regional series |
| `census_popest_state_alldata_csv` | Census Vintage 2025 state totals and components of change, `NST-EST2025-ALLDATA.csv` | Population-only table `NST-EST2025-POP.xlsx`, change/component tables, `POPCHG` dataset, Vintage 2024 |
| `ers_cpi_annual_percent_changes_csv` | USDA ERS annual percent changes in selected CPIs, 1974–2025, CSV | XLSX version, producer price indexes, 2024–2027 forecast table, historical forecast series |
| `acs_pums_2023_1yr_ma_person_csv` | ACS PUMS 2023 1-year Massachusetts person records, `csv_pma.zip` | Housing-unit records `csv_hma.zip`, 5-year files, 2022, other states, national `csv_pus.zip`, SAS |
| `nsf_sed_2023_tables_excel_zip` | NSF NCSES Survey of Earned Doctorates 2023 data tables, Excel-only ZIP | All-formats ZIP, PDF ZIP, single PDF of tables, survey description |
| `imf_weo_oct2026_entire_dataset_xlsx` | IMF World Economic Outlook October 2026 entire dataset, `WEOOct2026all.xlsx` | April 2026 release, WEO historical forecasts database, database appendix, transition guide |
| `nchs_natality_2024_us_data_zip` | CDC NCHS 2024 natality public-use file for the United States, `Nat2024us.zip` | U.S. territories file `Nat2024ps.zip`, 2023 and 2025 files, user guide |

## Validation and scope boundaries

- **Evaluated outcome:** initiation of the qualifying HTTP `GET` request, intercepted by ClawBench's Stage-1 CDP `Fetch.requestPaused` handler (`runtime-server/server.py`). As with the other request-initiation suites, interception deliberately fails the transfer once the request matches. The check does not assert anything about the downloaded file.
- **Offline checks:** [`tests/test_official_statistics_suite.py`](../../tests/test_official_statistics_suite.py) does the following:
  - validates all 12 `task.json` files against [`test-cases/task.schema.json`](../task.schema.json);
  - checks 18 accepted URL variants, including reordered query parameters;
  - rejects 66 near-miss URLs and wrong HTTP methods;
  - verifies SHA-256 parity with [`tests/fixtures/official_statistics_live_captures.json`](../../tests/fixtures/official_statistics_live_captures.json).
- **Live UI interception:** every task was executed twice from scratch against the live public website. Each run used a fresh headless Chrome profile over CDP, attached to ClawBench's unmodified `src/clawbench/runtime/runtime-server/server.py` (`CLAWBENCH_RECORDING_MODE=none` on macOS host Chrome, without the Linux Xvfb container). The run clicked through the portal's own controls until `server.py` wrote `interception.json`. All 24 of 24 trials matched, with identical URLs across repeats.
- **Not covered here:** paid-model agent rollouts, Stage-2 LLM judging, and human timing studies. All portals are public and need no login or payment credentials. None presented a CAPTCHA or anti-bot gate during validation. Portals that served an interstitial bot check to headless Chrome were left out.

## Running

```bash
uv run clawbench-run test-cases/official-statistics/acs_pums_2023_1yr_ma_person_csv --human
```
