"""Offline schema and near-miss predicate checks for the energy-and-grid-operations suite."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[1]
SUITE = ROOT / "test-cases" / "energy-and-grid-operations"
SCHEMA_PATH = ROOT / "test-cases" / "task.schema.json"

CASES: dict[str, dict[str, list[str]]] = {
    "epa_egrid2022_workbook": {
        "accept": [
            "https://www.epa.gov/system/files/documents/2024-01/egrid2022_data.xlsx",
            "https://epa.gov/system/files/documents/2024-01/egrid2022_data.xlsx",
        ],
        "reject": [
            "https://www.epa.gov/system/files/documents/2023-01/eGRID2021_data.xlsx",
            "https://www.epa.gov/system/files/documents/2024-01/egrid2022_data_metric.xlsx",
            "https://www.epa.gov/system/files/documents/2024-01/egrid2022_summary_tables.xlsx",
            "https://www.epa.gov/system/files/documents/2024-01/egrid2022_technical_guide.pdf",
            "https://www.epa.gov/egrid/download-data",
        ],
    },
    "opsd_europe_hourly_singleindex_csv": {
        "accept": [
            "https://data.open-power-system-data.org/time_series/2020-10-06/time_series_60min_singleindex.csv",
        ],
        "reject": [
            "https://data.open-power-system-data.org/time_series/2020-10-06/time_series_15min_singleindex.csv",
            "https://data.open-power-system-data.org/time_series/2020-10-06/time_series_30min_singleindex.csv",
            "https://data.open-power-system-data.org/time_series/2020-10-06/time_series_60min_multiindex.csv",
            "https://data.open-power-system-data.org/time_series/2020-10-06/time_series_60min_stacked.csv",
            "https://data.open-power-system-data.org/time_series/2020-10-06/time_series.sqlite",
            "https://data.open-power-system-data.org/time_series/2020-10-06/datapackage.json",
        ],
    },
    "opsd_conventional_power_plants_de_csv": {
        "accept": [
            "https://data.open-power-system-data.org/conventional_power_plants/2020-10-01/conventional_power_plants_DE.csv",
        ],
        "reject": [
            "https://data.open-power-system-data.org/conventional_power_plants/2020-10-01/conventional_power_plants_EU.csv",
            "https://data.open-power-system-data.org/conventional_power_plants/2020-10-01/conventional_power_plants.xlsx",
            "https://data.open-power-system-data.org/conventional_power_plants/2020-10-01/conventional_power_plants.sqlite",
            "https://data.open-power-system-data.org/renewable_power_plants/2020-08-25/renewable_power_plants_DE.csv",
        ],
    },
    "opsd_household_60min_singleindex_csv": {
        "accept": [
            "https://data.open-power-system-data.org/household_data/2020-04-15/household_data_60min_singleindex.csv",
        ],
        "reject": [
            "https://data.open-power-system-data.org/household_data/2020-04-15/household_data_1min_singleindex.csv",
            "https://data.open-power-system-data.org/household_data/2020-04-15/household_data_15min_singleindex.csv",
            "https://data.open-power-system-data.org/household_data/2020-04-15/household_data_60min_multiindex.csv",
            "https://data.open-power-system-data.org/household_data/2020-04-15/household_data.sqlite",
            "https://data.open-power-system-data.org/household_data/2020-04-15/datapackage.json",
        ],
    },
    "nrel_atb_2024_electricity_csv": {
        "accept": [
            "https://oedi-data-lake.s3.amazonaws.com/ATB/electricity/csv/2024/v2.0.0/ATBe.csv",
        ],
        "reject": [
            "https://oedi-data-lake.s3.amazonaws.com/ATB/electricity/parquet/2024/v2.0.0/ATBe.parquet",
            "https://oedi-data-lake.s3.amazonaws.com/ATB/electricity/csv/2023/v3.0.0/ATBe.csv",
            "https://oedi-data-lake.s3.amazonaws.com/ATB/electricity/csv/2024/v1.0.0/ATBe.csv",
            "https://oedi-data-lake.s3.amazonaws.com/ATB/transportation/csv/2024/ATBt.csv",
        ],
    },
    "nrel_atb_2024_electricity_parquet": {
        "accept": [
            "https://oedi-data-lake.s3.amazonaws.com/ATB/electricity/parquet/2024/v2.0.0/ATBe.parquet",
        ],
        "reject": [
            "https://oedi-data-lake.s3.amazonaws.com/ATB/electricity/csv/2024/v2.0.0/ATBe.csv",
            "https://oedi-data-lake.s3.amazonaws.com/ATB/electricity/parquet/2023/v3.0.0/ATBe.parquet",
            "https://oedi-data-lake.s3.amazonaws.com/ATB/electricity/parquet/2024/v1.0.0/ATBe.parquet",
        ],
    },
    "wri_global_power_plant_database_zip": {
        "accept": [
            "https://wri-dataportal-prod.s3.amazonaws.com/manual/global_power_plant_database_v_1_3.zip",
        ],
        "reject": [
            "https://wri-dataportal-prod.s3.amazonaws.com/manual/global_power_plant_database_v_1_2.zip",
            "https://wri-dataportal-prod.s3.amazonaws.com/manual/global_power_plant_database_v_1_1.zip",
            "https://wri-dataportal-prod.s3.amazonaws.com/manual/global_power_plant_database.csv",
            "https://datasets.wri.org/dataset/globalpowerplantdatabase",
        ],
    },
    "uk_neso_2024_demand_csv": {
        "accept": [
            "https://api.neso.energy/dataset/7a12172a-939c-404c-b581-a6128b74f588/resource/177f6fa4-ae49-4182-81ea-0c6b35f26ca6/download/demanddata_2024.csv",
        ],
        "reject": [
            "https://api.neso.energy/dataset/7a12172a-939c-404c-b581-a6128b74f588/resource/bf5ab335-9b40-4ea4-b93a-ab4af7bce003/download/demanddata_2023.csv",
            "https://api.neso.energy/dataset/7a12172a-939c-404c-b581-a6128b74f588/resource/177f6fa4-ae49-4182-81ea-0c6b35f26ca6/download/demanddata_2025.csv",
            "https://api.neso.energy/api/3/action/package_show?id=historic-demand-data",
        ],
    },
    "uk_carbon_intensity_fuel_factors_json": {
        "accept": [
            "https://api.carbonintensity.org.uk/intensity/factors",
            "https://api.carbonintensity.org.uk/intensity/factors/",
        ],
        "reject": [
            "https://api.carbonintensity.org.uk/intensity",
            "https://api.carbonintensity.org.uk/intensity/date",
            "https://api.carbonintensity.org.uk/generation",
            "https://api.carbonintensity.org.uk/regional",
            "https://api.carbonintensity.org.uk/intensity/stats/2024-01-01T00:00Z/2024-01-02T00:00Z",
        ],
    },
    "uk_carbon_intensity_generation_mix_json": {
        "accept": [
            "https://api.carbonintensity.org.uk/generation",
            "https://api.carbonintensity.org.uk/generation/",
        ],
        "reject": [
            "https://api.carbonintensity.org.uk/intensity/factors",
            "https://api.carbonintensity.org.uk/intensity",
            "https://api.carbonintensity.org.uk/regional",
            "https://api.carbonintensity.org.uk/generation/2024-01-01T00:00Z/pt24h",
        ],
    },
    "germany_smard_hourly_consumption_index_json": {
        "accept": [
            "https://www.smard.de/app/chart_data/410/DE/index_hour.json",
        ],
        "reject": [
            "https://www.smard.de/app/chart_data/410/DE/index_quarterhour.json",
            "https://www.smard.de/app/chart_data/410/DE/index_day.json",
            "https://www.smard.de/app/chart_data/410/DE/index_week.json",
            "https://www.smard.de/app/chart_data/410/AT/index_hour.json",
            "https://www.smard.de/app/chart_data/4169/DE/index_hour.json",
        ],
    },
    "fraunhofer_energy_charts_de_public_power_json": {
        "accept": [
            "https://api.energy-charts.info/public_power?country=de&start=2024-01-01&end=2024-01-02",
            "https://api.energy-charts.info/public_power?start=2024-01-01&end=2024-01-02&country=de",
        ],
        "reject": [
            "https://api.energy-charts.info/public_power?country=fr&start=2024-01-01&end=2024-01-02",
            "https://api.energy-charts.info/total_power?country=de&start=2024-01-01&end=2024-01-02",
            "https://api.energy-charts.info/price?bzn=DE-LU&start=2024-01-01&end=2024-01-02",
            "https://api.energy-charts.info/public_power?country=de&start=2024-01-01&end=2024-01-03",
            "https://api.energy-charts.info/public_power?country=de",
        ],
    },
    "energinet_dk_elspotprices_json": {
        "accept": [
            "https://api.energidataservice.dk/dataset/Elspotprices?limit=5",
        ],
        "reject": [
            "https://api.energidataservice.dk/dataset/Elspotprices?limit=10",
            "https://api.energidataservice.dk/dataset/Elspotprices",
            "https://api.energidataservice.dk/dataset/CO2Emis?limit=5",
            "https://api.energidataservice.dk/dataset/ElectricityProdex5MinRealtime?limit=5",
        ],
    },
    "owid_world_energy_dataset_csv": {
        "accept": [
            "https://raw.githubusercontent.com/owid/energy-data/master/owid-energy-data.csv",
            "https://raw.githubusercontent.com/owid/energy-data/refs/heads/master/owid-energy-data.csv",
        ],
        "reject": [
            "https://raw.githubusercontent.com/owid/energy-data/master/owid-energy-codebook.csv",
            "https://raw.githubusercontent.com/owid/energy-data/master/owid-energy-data.json",
            "https://raw.githubusercontent.com/owid/co2-data/master/owid-co2-data.csv",
            "https://github.com/owid/energy-data/blob/master/owid-energy-data.csv",
        ],
    },
}


def _load_task(slug: str) -> dict:
    return json.loads((SUITE / slug / "task.json").read_text(encoding="utf-8"))


def test_suite_inventory_matches_test_cases():
    found = sorted(p.parent.name for p in SUITE.glob("*/task.json"))
    assert found == sorted(CASES.keys())
    assert len(found) == 14


@pytest.mark.parametrize("slug", sorted(CASES.keys()))
def test_task_conforms_to_schema(slug: str):
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    validator = Draft202012Validator(schema)
    task = _load_task(slug)
    errors = list(validator.iter_errors(task))
    assert not errors, f"{slug} schema errors: {errors}"
    assert task["eval_schema"]["method"] == "GET"


@pytest.mark.parametrize("slug", sorted(CASES.keys()))
def test_url_pattern_accepts_and_rejects_near_misses(slug: str):
    task = _load_task(slug)
    pat = re.compile(task["eval_schema"]["url_pattern"])
    for url in CASES[slug]["accept"]:
        assert pat.search(url) is not None, f"{slug} rejected valid URL: {url}"
    for url in CASES[slug]["reject"]:
        assert pat.search(url) is None, f"{slug} accepted near-miss URL: {url}"
