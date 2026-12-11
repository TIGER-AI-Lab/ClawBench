"""Offline and live-capture checks for the official-statistics suite.

Each task's interceptor predicate must accept the requests a correct
completion issues, reject realistic near-miss requests on the same portal
(wrong series, seasonal adjustment, units, frequency, survey cycle,
record type, edition or export format), validate against ``test-cases/task.schema.json``, and match the
recorded live runtime-server captures.
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[1]
SUITE = ROOT / "test-cases" / "official-statistics"
SCHEMA_PATH = ROOT / "test-cases" / "task.schema.json"
CAPTURES = (
    Path(__file__).resolve().parent
    / "fixtures"
    / "official_statistics_live_captures.json"
)

CASES: dict[str, dict[str, list[str]]] = {
    "acs_pums_2023_1yr_ma_person_csv": {
        "accept": [
            "https://www2.census.gov/programs-surveys/acs/data/pums/2023/1-Year/csv_pma.zip",
        ],
        "reject": [
            "https://www2.census.gov/programs-surveys/acs/data/pums/2023/1-Year/csv_hma.zip",
            "https://www2.census.gov/programs-surveys/acs/data/pums/2023/5-Year/csv_pma.zip",
            "https://www2.census.gov/programs-surveys/acs/data/pums/2022/1-Year/csv_pma.zip",
            "https://www2.census.gov/programs-surveys/acs/data/pums/2023/1-Year/sas_pma.zip",
            "https://www2.census.gov/programs-surveys/acs/data/pums/2023/1-Year/csv_pme.zip",
            "https://www2.census.gov/programs-surveys/acs/data/pums/2023/1-Year/csv_pus.zip",
        ],
    },
    "census_popest_state_alldata_csv": {
        "accept": [
            "https://www2.census.gov/programs-surveys/popest/datasets/2020-2025/state/totals/NST-EST2025-ALLDATA.csv",
        ],
        "reject": [
            "https://www2.census.gov/programs-surveys/popest/tables/2020-2025/state/totals/NST-EST2025-POP.xlsx",
            "https://www2.census.gov/programs-surveys/popest/tables/2020-2025/state/totals/NST-EST2025-CHG.xlsx",
            "https://www2.census.gov/programs-surveys/popest/tables/2020-2025/state/totals/NST-EST2025-COMP.xlsx",
            "https://www2.census.gov/programs-surveys/popest/datasets/2020-2025/state/totals/NST-EST2025-POPCHG2020-2025.csv",
            "https://www2.census.gov/programs-surveys/popest/datasets/2020-2024/state/totals/NST-EST2024-ALLDATA.csv",
            "https://www2.census.gov/programs-surveys/popest/FTP2_Key.xlsx",
        ],
    },
    "eia_weekly_regular_gasoline_xls": {
        "accept": [
            "https://www.eia.gov/dnav/pet/hist_xls/EMM_EPMR_PTE_NUS_DPGw.xls",
        ],
        "reject": [
            "https://www.eia.gov/dnav/pet/hist_xls/EMM_EPMR_PTE_NUS_DPGm.xls",
            "https://www.eia.gov/dnav/pet/hist_xls/EMM_EPMR_PTE_NUS_DPGa.xls",
            "https://www.eia.gov/dnav/pet/hist_xls/EMM_EPMM_PTE_NUS_DPGw.xls",
            "https://www.eia.gov/dnav/pet/hist_xls/EMM_EPMP_PTE_NUS_DPGw.xls",
            "https://www.eia.gov/dnav/pet/hist_xls/EMM_EPM0_PTE_NUS_DPGw.xls",
            "https://www.eia.gov/dnav/pet/hist_xls/EMD_EPD2D_PTE_NUS_DPGw.xls",
            "https://www.eia.gov/dnav/pet/hist_xls/EMM_EPMR_PTE_R10_DPGw.xls",
            "https://www.eia.gov/dnav/pet/hist/LeafHandler.ashx?n=PET&s=EMM_EPMR_PTE_NUS_DPG&f=W",
        ],
    },
    "ers_cpi_annual_percent_changes_csv": {
        "accept": [
            "https://www.ers.usda.gov/media/6462/annual-percent-changes-in-selected-consumer-price-indexes-1974-through-2025.csv?v=98030",
            "https://www.ers.usda.gov/media/6462/annual-percent-changes-in-selected-consumer-price-indexes-1974-through-2025.csv",
        ],
        "reject": [
            "https://www.ers.usda.gov/media/6461/annual-percent-changes-in-selected-consumer-price-indexes-1974-through-2025.xlsx?v=74592",
            "https://www.ers.usda.gov/media/6470/annual-percent-changes-in-selected-producer-price-indexes-1974-through-2025.csv?v=76288",
            "https://www.ers.usda.gov/media/6460/changes-in-consumer-price-indexes-2024-through-2027.csv?v=25101",
            "https://www.ers.usda.gov/media/6463/historical-consumer-price-index-cpi-forecast-series.xlsx?v=47876",
            "https://www.ers.usda.gov/media/6462/annual-percent-changes-in-selected-consumer-price-indexes-1974-through-2024.csv",
        ],
    },
    "fred_cpi_yoy_annual_csv": {
        "accept": [
            "https://fred.stlouisfed.org/graph/fredgraph.csv?bgcolor=%23ebf3fb&chart_type=line&id=CPIAUCSL&scale=left&cosd=1947-01-01&coed=2026-11-01&fq=Annual&fam=avg&line_index=1&transformation=pc1&vintage_date=2026-12-10",
            "https://fred.stlouisfed.org/graph/fredgraph.csv?bgcolor=%23ebf3fb&chart_type=line&id=CPIAUCSL&scale=left&cosd=1947-01-01&coed=2026-11-01&fam=avg&fq=Annual&line_index=1&transformation=pc1&vintage_date=2026-12-10",
            "https://fred.stlouisfed.org/graph/fredgraph.csv?id=CPIAUCSL&fq=Annual&fam=avg&transformation=pc1",
        ],
        "reject": [
            "https://fred.stlouisfed.org/graph/fredgraph.csv?bgcolor=%23ebf3fb&chart_type=line&id=CPIAUCNS&scale=left&cosd=1947-01-01&coed=2026-11-01&fq=Annual&fam=avg&line_index=1&transformation=pc1&vintage_date=2026-12-10",
            "https://fred.stlouisfed.org/graph/fredgraph.csv?bgcolor=%23ebf3fb&chart_type=line&id=CPIAUCSL&scale=left&cosd=1947-01-01&coed=2026-11-01&fq=Annual&fam=avg&line_index=1&transformation=pch&vintage_date=2026-12-10",
            "https://fred.stlouisfed.org/graph/fredgraph.csv?bgcolor=%23ebf3fb&chart_type=line&id=CPIAUCSL&scale=left&cosd=1947-01-01&coed=2026-11-01&fq=Annual&fam=avg&line_index=1&transformation=lin&vintage_date=2026-12-10",
            "https://fred.stlouisfed.org/graph/fredgraph.csv?bgcolor=%23ebf3fb&chart_type=line&id=CPIAUCSL&scale=left&cosd=1947-01-01&coed=2026-11-01&fq=Annual&fam=avg&line_index=1&transformation=pca&vintage_date=2026-12-10",
            "https://fred.stlouisfed.org/graph/fredgraph.csv?bgcolor=%23ebf3fb&chart_type=line&id=CPIAUCSL&scale=left&cosd=1947-01-01&coed=2026-11-01&fq=Monthly&fam=avg&line_index=1&transformation=pc1&vintage_date=2026-12-10",
            "https://fred.stlouisfed.org/graph/fredgraph.csv?bgcolor=%23ebf3fb&chart_type=line&id=CPIAUCSL&scale=left&cosd=1947-01-01&coed=2026-11-01&fq=Quarterly&fam=avg&line_index=1&transformation=pc1&vintage_date=2026-12-10",
            "https://fred.stlouisfed.org/graph/fredgraph.csv?bgcolor=%23ebf3fb&chart_type=line&id=CPIAUCSL&scale=left&cosd=1947-01-01&coed=2026-11-01&fq=Annual&fam=eop&line_index=1&transformation=pc1&vintage_date=2026-12-10",
            "https://fred.stlouisfed.org/graph/fredgraph.xls?bgcolor=%23ebf3fb&chart_type=line&id=CPIAUCSL&scale=left&cosd=1947-01-01&coed=2026-11-01&fq=Annual&fam=avg&line_index=1&transformation=pc1&vintage_date=2026-12-10",
            "https://fred.stlouisfed.org/graph/fredgraph.csv?bgcolor=%23ebf3fb&chart_type=line&id=CPIAUCSL2&scale=left&cosd=1947-01-01&coed=2026-11-01&fq=Annual&fam=avg&line_index=1&transformation=pc1&vintage_date=2026-12-10",
            "https://fred.stlouisfed.org/series/CPIAUCSL",
        ],
    },
    "imf_weo_oct2026_entire_dataset_xlsx": {
        "accept": [
            "https://data.imf.org/-/media/iData/External-Storage/Documents/0FA3DC49A04D446E9D69DBEB29979E1C/en/WEOOct2026all.xlsx",
        ],
        "reject": [
            "https://data.imf.org/-/media/iData/External-Storage/Documents/D2AC2BB4C12C4A8CB2B6DAF1159263EB/en/WEOhistorical.xlsx",
            "https://data.imf.org/-/media/iData/External-Storage/Documents/C4182C5C54794FC48892DE8F6C74FF82/en/October-2026-WEO-Database-Appendix.pdf",
            "https://data.imf.org/-/media/iData/External-Storage/Documents/DDAF479A0D474D01AA7E1B8435396BFD/en/WEO_Database_Transition_Guide.pdf",
            "https://data.imf.org/-/media/iData/External-Storage/Documents/0FA3DC49A04D446E9D69DBEB29979E1C/en/WEOApr2026all.xlsx",
            "https://data.imf.org/en/Resource-Pages/Download-Excel-Add-in",
        ],
    },
    "nces_digest_2023_table_302_10_xlsx": {
        "accept": [
            "https://nces.ed.gov/programs/digest/d23/tables/xls/tabn302.10.xlsx",
        ],
        "reject": [
            "https://nces.ed.gov/programs/digest/d22/tables/xls/tabn302.10.xlsx",
            "https://nces.ed.gov/programs/digest/d23/tables/xls/tabn302.20.xlsx",
            "https://nces.ed.gov/programs/digest/d23/tables/dt23_302.10.asp",
            "https://nces.ed.gov/programs/digest/d23/tables/xls/tabn302.10a.xlsx",
        ],
    },
    "nchs_natality_2024_us_data_zip": {
        "accept": [
            "https://ftp.cdc.gov/pub/Health_Statistics/NCHS/Datasets/DVS/natality/Nat2024us.zip",
        ],
        "reject": [
            "https://ftp.cdc.gov/pub/Health_Statistics/NCHS/Datasets/DVS/natality/Nat2024ps.zip",
            "https://ftp.cdc.gov/pub/Health_Statistics/NCHS/Datasets/DVS/natality/Nat2023us.zip",
            "https://ftp.cdc.gov/pub/Health_Statistics/NCHS/Datasets/DVS/natality/Nat2025us.zip",
            "https://ftp.cdc.gov/pub/Health_Statistics/NCHS/Dataset_Documentation/DVS/natality/UserGuide2024.pdf",
        ],
    },
    "nhanes_2017_2018_demographics_xpt": {
        "accept": [
            "https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/2017/DataFiles/DEMO_J.xpt",
            "https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/2017/DataFiles/DEMO_J.XPT",
        ],
        "reject": [
            "https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/2015/DataFiles/DEMO_I.xpt",
            "https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/2017/DataFiles/P_DEMO.xpt",
            "https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/2021/DataFiles/DEMO_L.xpt",
            "https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/2017/DataFiles/DEMO_J.htm",
        ],
    },
    "nsf_sed_2023_tables_excel_zip": {
        "accept": [
            "https://ncses.nsf.gov/pubs/nsf24336/assets/technical-tables/nsf24336-technical-tables-tables-excels.zip",
        ],
        "reject": [
            "https://ncses.nsf.gov/pubs/nsf24336/assets/technical-tables/nsf24336-technical-tables-tables.zip",
            "https://ncses.nsf.gov/pubs/nsf24336/assets/technical-tables/nsf24336-technical-tables-tables-pdfs.zip",
            "https://ncses.nsf.gov/pubs/nsf24336/assets/nsf24336.pdf",
            "https://ncses.nsf.gov/pubs/ncses24011/assets/ncses24011.pdf",
        ],
    },
    "ons_cpih_annual_rate_csv": {
        "accept": [
            "https://www.ons.gov.uk/generator?format=csv&uri=/economy/inflationandpriceindices/timeseries/l55o/mm23",
            "https://www.ons.gov.uk/generator?uri=/economy/inflationandpriceindices/timeseries/l55o/mm23&format=csv",
        ],
        "reject": [
            "https://www.ons.gov.uk/generator?format=xls&uri=/economy/inflationandpriceindices/timeseries/l55o/mm23",
            "https://www.ons.gov.uk/generator?format=csv&uri=/economy/inflationandpriceindices/timeseries/l522/mm23",
            "https://www.ons.gov.uk/generator?format=csv&uri=/economy/inflationandpriceindices/timeseries/d7g7/mm23",
            "https://www.ons.gov.uk/generator?format=csv&uri=/economy/inflationandpriceindices/timeseries/l59c/mm23",
            "https://www.ons.gov.uk/generator?format=csv&uri=/economy/inflationandpriceindices/timeseries/l55o/mm23x",
            "https://www.ons.gov.uk/economy/inflationandpriceindices/timeseries/l55o/mm23",
        ],
    },
    "owid_life_expectancy_full_data": {
        "accept": [
            "https://ourworldindata.org/grapher/life-expectancy.zip?v=1&csvType=full&useColumnShortNames=false",
            "https://ourworldindata.org/grapher/life-expectancy.csv?v=1&csvType=full&useColumnShortNames=true",
        ],
        "reject": [
            "https://ourworldindata.org/grapher/life-expectancy.zip?v=1&csvType=filtered&useColumnShortNames=false",
            "https://ourworldindata.org/grapher/life-expectancy-at-age-65.zip?v=1&csvType=full&useColumnShortNames=false",
            "https://ourworldindata.org/grapher/life-expectancy.png",
            "https://ourworldindata.org/grapher/life-expectancy?overlay=download-data",
        ],
    },
}


def task_path(name: str) -> Path:
    return SUITE / name / "task.json"


def load(name: str) -> dict:
    return json.loads(task_path(name).read_text(encoding="utf-8"))


def matches(task: dict, url: str, method: str = "GET") -> bool:
    schema = task["eval_schema"]
    return bool(re.search(schema["url_pattern"], url)) and method == schema["method"]


def test_every_task_has_cases() -> None:
    assert sorted(p.name for p in SUITE.iterdir() if p.is_dir()) == sorted(CASES)


@pytest.mark.parametrize("name", sorted(CASES))
def test_task_validates_against_schema(name: str) -> None:
    validator = Draft202012Validator(
        json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    )
    task = load(name)
    errors = list(validator.iter_errors(task))
    assert not errors, [e.message for e in errors]
    assert set(task) == {"instruction", "eval_schema", "time_limit"}
    assert set(task["eval_schema"]) == {"url_pattern", "method"}
    assert task["eval_schema"]["method"] == "GET"
    assert 5 <= task["time_limit"] <= 30


@pytest.mark.parametrize("name", sorted(CASES))
def test_accepts_correct_requests(name: str) -> None:
    task = load(name)
    for url in CASES[name]["accept"]:
        assert matches(task, url), f"{name} should accept {url}"


@pytest.mark.parametrize("name", sorted(CASES))
def test_rejects_near_misses_and_wrong_methods(name: str) -> None:
    task = load(name)
    for url in CASES[name]["reject"]:
        assert not matches(task, url), f"{name} should reject {url}"
    assert not matches(task, CASES[name]["accept"][0], method="POST")


def test_live_captures_match_and_hashes_are_current() -> None:
    captures = json.loads(CAPTURES.read_text(encoding="utf-8"))
    assert sorted(captures) == sorted(CASES)
    for name, cap in captures.items():
        tpath = task_path(name)
        normalized_bytes = tpath.read_bytes().replace(b"\r\n", b"\n")
        expected_sha = hashlib.sha256(normalized_bytes).hexdigest()
        assert cap["task_json_sha256"] == expected_sha, f"stale hash for {name}"
        assert cap["runs_verified"] >= 2, f"fewer than 2 runs for {name}"
        assert matches(load(name), cap["url"], cap["method"]), name
