"""Schema and URL-pattern validation tests for hydrological-and-ocean-telemetry."""

from __future__ import annotations
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CAT_DIR = ROOT / "test-cases" / "hydrological-and-ocean-telemetry"

ACCEPT_CASES = {
    "noaa_ndbc_46042_stdmet_txt": "https://www.ndbc.noaa.gov/data/realtime2/46042.txt",
    "noaa_ndbc_46042_data_spec": "https://www.ndbc.noaa.gov/data/realtime2/46042.data_spec",
    "noaa_ndbc_41009_stdmet_txt": "https://www.ndbc.noaa.gov/data/realtime2/41009.txt",
    "noaa_ndbc_44013_stdmet_txt": "https://www.ndbc.noaa.gov/data/realtime2/44013.txt",
    "noaa_ndbc_active_stations_xml": "https://www.ndbc.noaa.gov/activestations.xml",
    "noaa_swpc_goes_primary_xrays_7d_json": "https://services.swpc.noaa.gov/json/goes/primary/xrays-7-day.json",
    "noaa_swpc_goes_secondary_xrays_7d_json": "https://services.swpc.noaa.gov/json/goes/secondary/xrays-7-day.json",
    "noaa_swpc_planetary_k_index_json": "https://services.swpc.noaa.gov/products/noaa-planetary-k-index.json",
    "noaa_swpc_noaa_scales_json": "https://services.swpc.noaa.gov/products/noaa-scales.json",
    "usgs_nwis_potomac_little_falls_iv_json": "https://waterservices.usgs.gov/nwis/iv/?format=json&sites=01646500&period=P1D&parameterCd=00060",
    "usgs_nwis_colorado_lees_ferry_iv_json": "https://waterservices.usgs.gov/nwis/iv/?format=json&sites=09380000&period=P1D&parameterCd=00060",
    "usgs_earthquake_all_day_geojson": "https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/all_day.geojson",
}

REJECT_CASES = {
    "noaa_ndbc_46042_stdmet_txt": [
        "https://www.ndbc.noaa.gov/data/realtime2/46042.spec",
        "https://www.ndbc.noaa.gov/data/realtime2/46026.txt",
    ],
    "noaa_ndbc_46042_data_spec": [
        "https://www.ndbc.noaa.gov/data/realtime2/46042.txt",
        "https://www.ndbc.noaa.gov/data/realtime2/46042.swdir",
    ],
    "noaa_ndbc_41009_stdmet_txt": [
        "https://www.ndbc.noaa.gov/data/realtime2/41010.txt",
        "https://www.ndbc.noaa.gov/data/realtime2/41009.spec",
    ],
    "noaa_ndbc_44013_stdmet_txt": [
        "https://www.ndbc.noaa.gov/data/realtime2/44013.spec",
        "https://www.ndbc.noaa.gov/data/realtime2/44025.txt",
    ],
    "noaa_ndbc_active_stations_xml": [
        "https://www.ndbc.noaa.gov/to_station.shtml",
        "https://www.ndbc.noaa.gov/rss/ndbc_obs_search.php",
    ],
    "noaa_swpc_goes_primary_xrays_7d_json": [
        "https://services.swpc.noaa.gov/json/goes/secondary/xrays-7-day.json",
        "https://services.swpc.noaa.gov/json/goes/primary/xrays-1-day.json",
    ],
    "noaa_swpc_goes_secondary_xrays_7d_json": [
        "https://services.swpc.noaa.gov/json/goes/primary/xrays-7-day.json",
        "https://services.swpc.noaa.gov/json/goes/secondary/xrays-3-day.json",
    ],
    "noaa_swpc_planetary_k_index_json": [
        "https://services.swpc.noaa.gov/products/noaa-planetary-k-index-forecast.json",
        "https://services.swpc.noaa.gov/products/noaa-planetary-k-index.txt",
    ],
    "noaa_swpc_noaa_scales_json": [
        "https://services.swpc.noaa.gov/products/noaa-planetary-k-index.json",
        "https://services.swpc.noaa.gov/products/alerts.json",
    ],
    "usgs_nwis_potomac_little_falls_iv_json": [
        "https://waterservices.usgs.gov/nwis/dv/?format=json&sites=01646500&period=P1D&parameterCd=00060",
        "https://waterservices.usgs.gov/nwis/iv/?format=json&sites=01646500&period=P7D&parameterCd=00060",
    ],
    "usgs_nwis_colorado_lees_ferry_iv_json": [
        "https://waterservices.usgs.gov/nwis/iv/?format=json&sites=09380000&period=P1D&parameterCd=00065",
        "https://waterservices.usgs.gov/nwis/dv/?format=json&sites=09380000&period=P1D&parameterCd=00060",
    ],
    "usgs_earthquake_all_day_geojson": [
        "https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/4.5_day.geojson",
        "https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/all_week.geojson",
    ],
}


class TestHydroOceanSuite(unittest.TestCase):
    def test_twelve_valid_tasks_and_patterns(self):
        task_files = sorted(CAT_DIR.glob("*/task.json"))
        self.assertEqual(len(task_files), 12)
        for tf in task_files:
            tid = tf.parent.name
            data = json.loads(tf.read_text(encoding="utf-8"))
            self.assertIn("instruction", data)
            self.assertEqual(data["eval_schema"]["method"], "GET")
            pat = re.compile(data["eval_schema"]["url_pattern"])
            self.assertRegex(ACCEPT_CASES[tid], pat)
            for bad in REJECT_CASES[tid]:
                self.assertNotRegex(bad, pat)


if __name__ == "__main__":
    unittest.main()
