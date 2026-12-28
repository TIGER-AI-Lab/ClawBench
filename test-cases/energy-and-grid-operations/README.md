# Energy and grid operations workflows

This proposed category contains 14 public-portal browser and data-retrieval workflows covering electricity generation registries, high-resolution grid load and renewable time series, carbon-intensity factors, power-market day-ahead prices, and technology cost baselines across US, UK, European, and global energy agencies. Released V1/V2 corpora and framework code are unchanged.

Every portal exposes closely adjacent near-misses beside the requested target: earlier annual editions (`eGRID2021` vs `egrid2022`), mismatched temporal resolutions (`15min`/`30min`/`quarterhour` vs `60min`/`hour`), alternative layouts (`multiindex`/`stacked` vs `singleindex`), sibling formats (`CSV` vs `Parquet` vs `SQLite`), neighboring regions (`AT`/`EU`/`FR` vs `DE`), or sibling API endpoints (`/intensity` vs `/intensity/factors` vs `/generation`).

| Workflow | Target artifact | Key near-misses excluded |
|---|---|---|
| `epa_egrid2022_workbook` | US EPA eGRID 2022 complete workbook (`egrid2022_data.xlsx`) | Earlier eGRID editions (2021), metric workbooks, summary tables, technical PDF |
| `opsd_europe_hourly_singleindex_csv` | OPSD 2020-10-06 60-minute single-index European time series CSV | 15-min/30-min CSVs, multiindex/stacked layouts, SQLite, `datapackage.json` |
| `opsd_conventional_power_plants_de_csv` | OPSD 2020-10-01 Germany conventional power plants CSV | EU aggregate (`_EU.csv`), renewable plants, Excel/SQLite exports |
| `opsd_household_60min_singleindex_csv` | OPSD 2020-04-15 60-minute single-index household PV/load CSV | 1-min/15-min CSVs, multiindex layout, SQLite, `datapackage.json` |
| `nrel_atb_2024_electricity_csv` | NREL OEDI 2024 v2.0.0 Electricity ATB CSV (`ATBe.csv`) | Parquet (`ATBe.parquet`), earlier 2023/v1.0.0 releases, Transportation ATB |
| `nrel_atb_2024_electricity_parquet` | NREL OEDI 2024 v2.0.0 Electricity ATB Parquet (`ATBe.parquet`) | CSV (`ATBe.csv`), earlier 2023/v1.0.0 releases |
| `wri_global_power_plant_database_zip` | WRI Global Power Plant Database v1.3.0 complete ZIP archive | Earlier v1.2/v1.1 archives, standalone CSV, HTML landing page |
| `uk_neso_2024_demand_csv` | UK NESO 2024 half-hourly historic electricity demand CSV | 2023/2025 demand CSVs, CKAN package JSON metadata |
| `uk_carbon_intensity_fuel_factors_json` | UK Carbon Intensity API official fuel emission factors JSON | Live `/intensity`, `/generation`, `/regional`, date-range statistics |
| `uk_carbon_intensity_generation_mix_json` | UK Carbon Intensity API current national generation mix JSON | `/intensity/factors`, `/intensity`, `/regional`, historical window endpoints |
| `germany_smard_hourly_consumption_index_json` | Bundesnetzagentur SMARD filter 410 (`DE`) hourly index JSON | Quarter-hour/day/week indices, `AT` region, other filter IDs |
| `fraunhofer_energy_charts_de_public_power_json` | Fraunhofer ISE Energy-Charts `DE` public power JSON (2024-01-01 to 2024-01-02) | Other countries (`fr`), `/total_power`, `/price`, wrong date windows |
| `energinet_dk_elspotprices_json` | Energinet Energi Data Service `Elspotprices` JSON (`limit=5`) | Other limits, unfiltered full table, `CO2Emis`, `ElectricityProdex5MinRealtime` |
| `owid_world_energy_dataset_csv` | OWID Energy master branch primary dataset (`owid-energy-data.csv`) | Codebook CSV, JSON export, `owid-co2-data.csv`, GitHub HTML blob view |

## Validation and scope boundaries

- **Evaluated outcome:** initiation of the qualifying HTTP `GET` request intercepted by ClawBench's Stage-1 CDP request matcher. Interception stops transfer upon match and does not assert post-download file parsing.
- **Offline checks:** [`tests/test_energy_and_grid_operations_suite.py`](../../tests/test_energy_and_grid_operations_suite.py) validates all 14 `task.json` files against [`test-cases/task.schema.json`](../task.schema.json), verifies 18 accepted canonical URL variants, and rejects 66 realistic near-miss URLs and non-GET HTTP methods.
- **Live endpoint verification:** all 14 canonical download/API URLs were checked directly against their live public servers and returned HTTP 200 with no login wall, payment requirement, or CAPTCHA gate.
- **Not covered here:** paid-model agent rollouts, Stage-2 LLM judging, and human timing studies.

## Running

```bash
uv run clawbench-run test-cases/energy-and-grid-operations/epa_egrid2022_workbook --human
```
