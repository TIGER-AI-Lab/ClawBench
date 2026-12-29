"""Offline and live-capture checks for the geospatial-and-earth-observation suite.

Each task's interceptor predicate must accept the requests a correct
completion issues, reject realistic near-miss requests on the same portal
(wrong DEM resolution, satellite sensor, product level, map scale, UTM zone,
geoid model, administrative level, extract format, or schema version),
validate against ``test-cases/task.schema.json``, and match the recorded
live endpoint captures.
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[1]
SUITE = ROOT / "test-cases" / "geospatial-and-earth-observation"
SCHEMA_PATH = ROOT / "test-cases" / "task.schema.json"
CAPTURES = (
    Path(__file__).resolve().parent
    / "fixtures"
    / "geospatial_and_earth_observation_live_captures.json"
)

CASES: dict[str, dict[str, list[str]]] = {
    "earthsearch_cop_dem_glo30_stac_json": {
        "accept": [
            "https://earth-search.aws.element84.com/v1/collections/cop-dem-glo-30",
            "https://earth-search.aws.element84.com/v1/collections/cop-dem-glo-30/",
        ],
        "reject": [
            "https://earth-search.aws.element84.com/v1/collections/cop-dem-glo-90",
            "https://earth-search.aws.element84.com/v1/collections/sentinel-2-l2a",
            "https://earth-search.aws.element84.com/v1/collections/sentinel-2-c1-l2a",
            "https://earth-search.aws.element84.com/v1/collections/landsat-c2-l2",
            "https://earth-search.aws.element84.com/v1/collections",
            "https://earth-search.aws.element84.com/v1/collections/cop-dem-glo-30/items",
        ],
    },
    "geoboundaries_jpn_adm1_json": {
        "accept": [
            "https://www.geoboundaries.org/api/current/gbOpen/JPN/ADM1/",
            "https://geoboundaries.org/api/current/gbOpen/JPN/ADM1",
        ],
        "reject": [
            "https://www.geoboundaries.org/api/current/gbOpen/JPN/ADM0/",
            "https://www.geoboundaries.org/api/current/gbOpen/JPN/ADM2/",
            "https://www.geoboundaries.org/api/current/gbHumanitarian/JPN/ADM1/",
            "https://www.geoboundaries.org/api/current/gbAuthoritative/JPN/ADM1/",
            "https://www.geoboundaries.org/api/current/gbOpen/KOR/ADM1/",
            "https://www.geoboundaries.org/api/current/gbOpen/ALL/ADM1/",
            "https://www.geoboundaries.org/api/current/gbOpen/JPN/ADM1/items",
        ],
    },
    "geofabrik_monaco_osm_pbf": {
        "accept": [
            "https://download.geofabrik.de/europe/monaco-latest.osm.pbf",
        ],
        "reject": [
            "https://download.geofabrik.de/europe/monaco-latest.osm.bz2",
            "https://download.geofabrik.de/europe/monaco-latest-free.shp.zip",
            "https://download.geofabrik.de/europe/monaco.poly",
            "https://download.geofabrik.de/europe/monaco-latest.osm.pbf.md5",
            "https://download.geofabrik.de/europe/andorra-latest.osm.pbf",
            "https://download.geofabrik.de/europe-latest.osm.pbf",
            "https://download.geofabrik.de/europe/monaco.html",
        ],
    },
    "geoparquet_v110_schema_json": {
        "accept": [
            "https://geoparquet.org/releases/v1.1.0/schema.json",
            "https://www.geoparquet.org/releases/v1.1.0/schema.json",
        ],
        "reject": [
            "https://geoparquet.org/releases/v1.0.0/schema.json",
            "https://geoparquet.org/releases/v1.0.0-beta.1/schema.json",
            "https://geoparquet.org/releases/v1.1.0/metadata.json",
            "https://geoparquet.org/releases/v1.1.0/",
            "https://geoparquet.org/releases/v1.1.0/schema.json.bak",
            "https://geoparquet.org/",
        ],
    },
    "nasa_cmr_hlss30_v2_stac_json": {
        "accept": [
            "https://cmr.earthdata.nasa.gov/stac/LPCLOUD/collections/HLSS30_2.0",
            "https://cmr.earthdata.nasa.gov/stac/LPCLOUD/collections/HLSS30_2.0/",
        ],
        "reject": [
            "https://cmr.earthdata.nasa.gov/stac/LPCLOUD/collections/HLSL30_2.0",
            "https://cmr.earthdata.nasa.gov/stac/LPCLOUD/collections/ASTGTM_003",
            "https://cmr.earthdata.nasa.gov/stac/LPCLOUD/collections/MOD09GA_061",
            "https://cmr.earthdata.nasa.gov/stac/LPCLOUD/collections",
            "https://cmr.earthdata.nasa.gov/stac/LPCLOUD/collections/HLSS30_2.0/items",
            "https://cmr.earthdata.nasa.gov/stac/LPCLOUD/search",
        ],
    },
    "natural_earth_50m_coastline_zip": {
        "accept": [
            "https://naciscdn.org/naturalearth/50m/physical/ne_50m_coastline.zip",
            "https://www.naturalearthdata.com/http//www.naturalearthdata.com/download/50m/physical/ne_50m_coastline.zip",
        ],
        "reject": [
            "https://naciscdn.org/naturalearth/10m/physical/ne_10m_coastline.zip",
            "https://naciscdn.org/naturalearth/110m/physical/ne_110m_coastline.zip",
            "https://naciscdn.org/naturalearth/50m/physical/ne_50m_land.zip",
            "https://naciscdn.org/naturalearth/50m/physical/ne_50m_ocean.zip",
            "https://naciscdn.org/naturalearth/50m/cultural/ne_50m_admin_0_countries.zip",
            "https://www.naturalearthdata.com/downloads/50m-physical-vectors/",
        ],
    },
    "proj_cdn_us_geoid18_conus_tif": {
        "accept": [
            "https://cdn.proj.org/us_noaa_g2018u0.tif",
        ],
        "reject": [
            "https://cdn.proj.org/us_noaa_g2018p0.tif",
            "https://cdn.proj.org/us_noaa_g2012bu0.tif",
            "https://cdn.proj.org/us_noaa_geoid09_conus.tif",
            "https://cdn.proj.org/us_noaa_g2018u0.tif.asc",
            "https://cdn.proj.org/files.geojson",
            "https://cdn.proj.org/",
        ],
    },
    "spatialref_epsg32610_prettywkt_txt": {
        "accept": [
            "https://spatialreference.org/ref/epsg/32610/prettywkt.txt",
            "https://www.spatialreference.org/ref/epsg/32610/prettywkt.txt",
        ],
        "reject": [
            "https://spatialreference.org/ref/epsg/32610/proj4.txt",
            "https://spatialreference.org/ref/epsg/32610/esriwkt.txt",
            "https://spatialreference.org/ref/epsg/32610/projjson.json",
            "https://spatialreference.org/ref/epsg/32610/ogcwkt/",
            "https://spatialreference.org/ref/epsg/32710/prettywkt.txt",
            "https://spatialreference.org/ref/epsg/32611/prettywkt.txt",
            "https://spatialreference.org/ref/epsg/32610/",
        ],
    },
    "stac_v100_item_schema_json": {
        "accept": [
            "https://schemas.stacspec.org/v1.0.0/item-spec/json-schema/item.json",
        ],
        "reject": [
            "https://schemas.stacspec.org/v1.0.0/collection-spec/json-schema/collection.json",
            "https://schemas.stacspec.org/v1.0.0/catalog-spec/json-schema/catalog.json",
            "https://schemas.stacspec.org/v1.0.0/item-spec/json-schema/basics.json",
            "https://schemas.stacspec.org/v1.1.0/item-spec/json-schema/item.json",
            "https://schemas.stacspec.org/v0.9.0/item-spec/json-schema/item.json",
            "https://schemas.stacspec.org/v1.0.0/item-spec/json-schema/datetime.json",
        ],
    },
    "usgs_landsat_c2l2_sr_stac_json": {
        "accept": [
            "https://landsatlook.usgs.gov/stac-server/collections/landsat-c2l2-sr",
            "https://landsatlook.usgs.gov/stac-server/collections/landsat-c2l2-sr/",
        ],
        "reject": [
            "https://landsatlook.usgs.gov/stac-server/collections/landsat-c2l1",
            "https://landsatlook.usgs.gov/stac-server/collections/landsat-c2l2-st",
            "https://landsatlook.usgs.gov/stac-server/collections/landsat-c2l2alb-sr",
            "https://landsatlook.usgs.gov/stac-server/collections/landsat-c2l3-ba",
            "https://landsatlook.usgs.gov/stac-server/collections",
            "https://landsatlook.usgs.gov/stac-server/collections/landsat-c2l2-sr/items",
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
