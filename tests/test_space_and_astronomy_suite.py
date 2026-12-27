"""Offline schema, predicate, and live-verification checks for space-and-astronomy.

Each task's interceptor predicate must accept the requests a correct
completion issues, reject realistic near-miss requests on the same portal
(wrong export formats, revisions, spacecraft/catalog identifiers, time
resolutions, or HTML viewer pages), validate against
``test-cases/task.schema.json``, and match the recorded live-verification
fixture hashes.
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[1]
SUITE = ROOT / "test-cases" / "space-and-astronomy"
SCHEMA_PATH = ROOT / "test-cases" / "task.schema.json"
CAPTURES = (
    Path(__file__).resolve().parent
    / "fixtures"
    / "space_and_astronomy_live_captures.json"
)

CASES: dict[str, dict[str, list[str]]] = {
    "celestrak_stations_gp_json": {
        "accept": [
            "https://celestrak.org/NORAD/elements/gp.php?GROUP=stations&FORMAT=json",
            "https://celestrak.org/NORAD/elements/gp.php?FORMAT=json&GROUP=stations",
            "https://celestrak.com/NORAD/elements/gp.php?GROUP=stations&FORMAT=json",
            "https://celestrak.org/NORAD/elements/gp.php?group=stations&format=json",
        ],
        "reject": [
            "https://celestrak.org/NORAD/elements/gp.php?GROUP=stations&FORMAT=csv",
            "https://celestrak.org/NORAD/elements/gp.php?GROUP=stations&FORMAT=tle",
            "https://celestrak.org/NORAD/elements/gp.php?GROUP=stations&FORMAT=xml",
            "https://celestrak.org/NORAD/elements/gp.php?GROUP=stations&FORMAT=json-pretty",
            "https://celestrak.org/NORAD/elements/gp.php?GROUP=active&FORMAT=json",
            "https://celestrak.org/NORAD/elements/gp.php?CATNR=25544&FORMAT=json",
            "https://celestrak.org/NORAD/elements/table.php?GROUP=stations&FORMAT=json",
        ],
    },
    "exomast_trappist1b_properties_json": {
        "accept": [
            "https://exo.mast.stsci.edu/api/v0.1/exoplanets/TRAPPIST-1%20b/properties/",
            "https://exo.mast.stsci.edu/api/v0.1/exoplanets/TRAPPIST-1%20b/properties",
            "https://exo.mast.stsci.edu/api/v0.1/exoplanets/TRAPPIST-1+b/properties/",
        ],
        "reject": [
            "https://exo.mast.stsci.edu/api/v0.1/exoplanets/TRAPPIST-1%20c/properties/",
            "https://exo.mast.stsci.edu/api/v0.1/exoplanets/TRAPPIST-1%20e/properties/",
            "https://exo.mast.stsci.edu/api/v0.1/exoplanets/Kepler-186%20f/properties/",
            "https://exo.mast.stsci.edu/api/v0.1/exoplanets/identifiers/?name=TRAPPIST-1%20b",
            "https://exo.mast.stsci.edu/api/v0.1/exoplanets/TRAPPIST-1%20b/spectra/",
            "https://exo.mast.stsci.edu/api/v0.1/exoplanets/TRAPPIST-1%20b/",
            "https://exo.mast.stsci.edu/exomast_planet.html?planet=TRAPPIST-1b",
        ],
    },
    "fermi_4fgl_dr4_catalog_fits": {
        "accept": [
            "https://fermi.gsfc.nasa.gov/ssc/data/access/lat/14yr_catalog/gll_psc_v35.fit",
        ],
        "reject": [
            "https://fermi.gsfc.nasa.gov/ssc/data/access/lat/14yr_catalog/gll_psc_v32.xml",
            "https://fermi.gsfc.nasa.gov/ssc/data/access/lat/14yr_catalog/gll_psc_v34.fit",
            "https://fermi.gsfc.nasa.gov/ssc/data/access/lat/14yr_catalog/gll_psc_v35.fit.gz",
            "https://fermi.gsfc.nasa.gov/ssc/data/access/lat/14yr_catalog/detthresh_P8R3_14years_PL22.fits",
            "https://fermi.gsfc.nasa.gov/ssc/data/access/lat/14yr_catalog/gll_iem_uw1216_v13.fits",
            "https://fermi.gsfc.nasa.gov/ssc/data/access/lat/12yr_catalog/gll_psc_v31.fit",
            "https://fermi.gsfc.nasa.gov/ssc/data/access/lat/14yr_catalog/",
        ],
    },
    "gfz_geomagnetic_kp_since_1932_txt": {
        "accept": [
            "https://kp.gfz.de/fileadmin/files_for_gfz_cms/Kp_ap_Ap_SN_F107_since_1932.txt",
            "https://kp.gfz.de/app/files/Kp_ap_Ap_SN_F107_since_1932.txt",
            "https://kp.gfz-potsdam.de/app/files/Kp_ap_Ap_SN_F107_since_1932.txt",
        ],
        "reject": [
            "https://kp.gfz.de/fileadmin/files_for_gfz_cms/Kp_ap_since_1932.txt",
            "https://kp.gfz.de/fileadmin/files_for_gfz_cms/Kp_ap_Ap_SN_F107_nowcast.txt",
            "https://kp.gfz.de/fileadmin/files_for_gfz_cms/Kp_ap_nowcast.txt",
            "https://kp.gfz.de/app/files/Kp_ap_since_1932.txt",
            "https://kp.gfz.de/app/format/Kp_ap_Ap_SN_F107_format.txt",
            "https://kp.gfz.de/app/files/Hp30_ap30_since_1985.txt",
            "https://kp.gfz.de/en/data",
        ],
    },
    "gwosc_gw150914_v3_event_json": {
        "accept": [
            "https://gwosc.org/eventapi/json/GWTC-1-confident/GW150914/v3",
            "https://gwosc.org/eventapi/json/GWTC-1-confident/GW150914/v3/",
            "https://www.gwosc.org/eventapi/json/GWTC-1-confident/GW150914/v3",
        ],
        "reject": [
            "https://gwosc.org/eventapi/json/GWTC-1-confident/GW150914/v2",
            "https://gwosc.org/eventapi/json/GWTC-1-confident/GW150914/v1",
            "https://gwosc.org/eventapi/csv/GWTC-1-confident/GW150914/v3",
            "https://gwosc.org/eventapi/json/GWTC-1-confident/",
            "https://gwosc.org/eventapi/json/GWTC-1-confident/GW170817/v3",
            "https://gwosc.org/eventapi/json/GWTC-3-confident/GW200129_065458/v1",
            "https://gwosc.org/eventapi/html/GWTC-1-confident/GW150914/v3",
        ],
    },
    "iers_bulletin_c_leap_seconds_txt": {
        "accept": [
            "https://datacenter.iers.org/data/latestVersion/bulletinC.txt",
        ],
        "reject": [
            "https://datacenter.iers.org/data/latestVersion/bulletinA.txt",
            "https://datacenter.iers.org/data/latestVersion/bulletinB.txt",
            "https://datacenter.iers.org/data/latestVersion/bulletinD.txt",
            "https://datacenter.iers.org/data/latestVersion/bulletinC.xml",
            "https://datacenter.iers.org/data/latestVersion/finals.all.iau2000.txt",
            "https://hpiers.obspm.fr/iers/bul/bulc/Leap_Second.dat",
            "https://datacenter.iers.org/bulletins.php",
        ],
    },
    "jpl_sentry_bennu_impact_json": {
        "accept": [
            "https://ssd-api.jpl.nasa.gov/sentry.api?des=101955",
        ],
        "reject": [
            "https://ssd-api.jpl.nasa.gov/sentry.api",
            "https://ssd-api.jpl.nasa.gov/sentry.api?all=1",
            "https://ssd-api.jpl.nasa.gov/sentry.api?removed=1",
            "https://ssd-api.jpl.nasa.gov/sentry.api?des=29075",
            "https://ssd-api.jpl.nasa.gov/sentry.api?des=99942",
            "https://ssd-api.jpl.nasa.gov/sbdb.api?sstr=101955",
            "https://ssd-api.jpl.nasa.gov/cad.api?des=101955",
        ],
    },
    "mpc_pha_orbit_elements_txt": {
        "accept": [
            "https://www.minorplanetcenter.net/iau/MPCORB/PHA.txt",
            "https://minorplanetcenter.net/iau/MPCORB/PHA.txt",
        ],
        "reject": [
            "https://www.minorplanetcenter.net/iau/MPCORB/NEA.txt",
            "https://www.minorplanetcenter.net/iau/MPCORB/MPCORB.DAT",
            "https://www.minorplanetcenter.net/iau/MPCORB/MPCORB.DAT.gz",
            "https://minorplanetcenter.net/Extended_Files/pha_extended.json.gz",
            "https://minorplanetcenter.net/Extended_Files/nea_extended.dat.gz",
            "https://www.minorplanetcenter.net/iau/MPCORB/CometEls.txt",
            "https://www.minorplanetcenter.net/iau/MPCORB/Distant.txt",
        ],
    },
    "naif_spice_leapseconds_tls": {
        "accept": [
            "https://naif.jpl.nasa.gov/pub/naif/generic_kernels/lsk/naif0012.tls",
        ],
        "reject": [
            "https://naif.jpl.nasa.gov/pub/naif/generic_kernels/lsk/naif0012.tls.pc",
            "https://naif.jpl.nasa.gov/pub/naif/generic_kernels/lsk/latest_leapseconds.tls",
            "https://naif.jpl.nasa.gov/pub/naif/generic_kernels/lsk/latest_leapseconds.tls.pc",
            "https://naif.jpl.nasa.gov/pub/naif/generic_kernels/lsk/naif0011.tls",
            "https://naif.jpl.nasa.gov/pub/naif/generic_kernels/lsk/aareadme.txt",
            "https://naif.jpl.nasa.gov/pub/naif/generic_kernels/spk/planets/de440.bsp",
            "https://naif.jpl.nasa.gov/pub/naif/generic_kernels/lsk/",
        ],
    },
    "silso_monthly_sunspot_csv": {
        "accept": [
            "https://www.sidc.be/SILSO/DATA/SN_m_tot_V2.0.csv",
            "https://sidc.be/SILSO/DATA/SN_m_tot_V2.0.csv",
            "https://www.sidc.be/silso/DATA/SN_m_tot_V2.0.csv",
        ],
        "reject": [
            "https://www.sidc.be/SILSO/DATA/SN_m_tot_V2.0.txt",
            "https://www.sidc.be/SILSO/DATA/SN_d_tot_V2.0.csv",
            "https://www.sidc.be/SILSO/DATA/SN_ms_tot_V2.0.csv",
            "https://www.sidc.be/SILSO/DATA/SN_y_tot_V2.0.csv",
            "https://www.sidc.be/SILSO/DATA/SN_m_hem_V2.0.csv",
            "https://www.sidc.be/SILSO/DATA/EISN/EISN_current.csv",
            "https://www.sidc.be/SILSO/datafiles",
        ],
    },
    "spdf_omni2_2024_hourly_dat": {
        "accept": [
            "https://spdf.gsfc.nasa.gov/pub/data/omni/low_res_omni/omni2_2024.dat",
        ],
        "reject": [
            "https://spdf.gsfc.nasa.gov/pub/data/omni/low_res_omni/omni2_2023.dat",
            "https://spdf.gsfc.nasa.gov/pub/data/omni/low_res_omni/omni2_2025.dat",
            "https://spdf.gsfc.nasa.gov/pub/data/omni/low_res_omni/omni2_all_years.dat",
            "https://spdf.gsfc.nasa.gov/pub/data/omni/low_res_omni/omni2.text",
            "https://spdf.gsfc.nasa.gov/pub/data/omni/low_res_omni/omni2_2024_m.dat",
            "https://spdf.gsfc.nasa.gov/pub/data/omni/high_res_omni/omni_min2024.asc",
            "https://spdf.gsfc.nasa.gov/pub/data/omni/low_res_omni/",
        ],
    },
    "swpc_observed_solar_cycle_json": {
        "accept": [
            "https://services.swpc.noaa.gov/json/solar-cycle/observed-solar-cycle-indices.json",
        ],
        "reject": [
            "https://services.swpc.noaa.gov/json/solar-cycle/predicted-solar-cycle.json",
            "https://services.swpc.noaa.gov/json/solar-cycle/solar-cycle-25-predicted.json",
            "https://services.swpc.noaa.gov/json/solar-cycle/2019-predicted-solar-cycle.json",
            "https://services.swpc.noaa.gov/json/solar-cycle/f10-7cm-flux.json",
            "https://services.swpc.noaa.gov/json/solar-cycle/f10-7cm-flux-smoothed.json",
            "https://services.swpc.noaa.gov/products/noaa-planetary-k-index.json",
            "https://services.swpc.noaa.gov/json/solar-cycle/",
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
