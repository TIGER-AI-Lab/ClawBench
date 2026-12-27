# Space and astronomy retrieval workflows

This proposed category contains 12 public-portal workflows spanning orbital mechanics, planetary defense, spacecraft SPICE navigation, space weather, solar physics, geomagnetism, minor-body astrometry, Earth rotation and timekeeping, gravitational-wave astrophysics, exoplanet science, high-energy gamma-ray astrophysics, and solar-wind heliophysics. Released V1/V2 corpora and framework code are unchanged.

Each portal places the requested scientific artifact beside realistic near-misses on the same directory or endpoint: compact JSON orbital elements beside TLE/CSV/XML and HTML table viewers, observed solar-cycle series beside predicted forecasts, pinned Unix-LF SPICE leapseconds kernels beside Windows CRLF `.pc` and unpinned `latest_` aliases, combined `Kp`/`ap`/`Ap`/`SN`/`F10.7` historical records beside `Kp`/`ap`-only or 30-day nowcast files, and versioned gravitational-wave event records beside earlier revisions or catalog-wide summaries.

| Workflow | Target artifact | Key near-misses excluded |
|---|---|---|
| `celestrak_stations_gp_json` | CelesTrak active Space Stations GP elements in compact JSON (`gp.php?GROUP=stations&FORMAT=json`) | TLE/2LE, CSV, XML, KVN, `json-pretty`, `table.php` HTML views, single `CATNR`, other groups (`active`, `starlink`) |
| `exomast_trappist1b_properties_json` | STScI Exo.MAST `TRAPPIST-1 b` properties JSON (`/api/v0.1/exoplanets/TRAPPIST-1%20b/properties/`) | Sibling planets (`TRAPPIST-1 c`..`h`), `/identifiers/`, `/spectra/`, other exoplanets, HTML viewer |
| `fermi_4fgl_dr4_catalog_fits` | NASA Fermi-LAT 14-Year Point Source Catalog (4FGL-DR4) FITS table (`gll_psc_v35.fit`) | XML model (`gll_psc_v32.xml`), older `gll_psc_v34.fit`, diffuse templates, detection threshold FITS, README |
| `gfz_geomagnetic_kp_since_1932_txt` | GFZ Potsdam combined historical `Kp`/`ap`/`Ap`/`SN`/`F10.7` record since 1932 (`Kp_ap_Ap_SN_F107_since_1932.txt`) | `Kp_ap_since_1932.txt`, 30-day `*_nowcast.txt`, `*_format.txt`, `Hp30`/`Hp60`, HTML data page |
| `gwosc_gw150914_v3_event_json` | GWOSC LIGO/Virgo/KAGRA `GW150914` version 3 JSON (`GWTC-1-confident/GW150914/v3`) | `v1`/`v2` revisions, CSV exports, catalog-wide JSON, other events (`GW170817`), `GWTC-3-confident`, HTML |
| `iers_bulletin_c_leap_seconds_txt` | IERS Data Center latest plain-text Bulletin C leap-second announcement (`bulletinC.txt`) | `bulletinA.txt`, `bulletinB.txt`, `bulletinD.txt`, `bulletinC.xml`, `finals2000A.all`, HTML index |
| `jpl_sentry_bennu_impact_json` | NASA JPL CNEOS Sentry impact-risk JSON for asteroid `101955` Bennu (`sentry.api?des=101955`) | Full summary without `des`, `removed=1`, other asteroids (`29075`, `99942`), `sbdb.api`, `cad.api`, HTML page |
| `mpc_pha_orbit_elements_txt` | IAU Minor Planet Center Potentially Hazardous Asteroids MPCORB file (`iau/MPCORB/PHA.txt`) | `NEA.txt`, `MPCORB.DAT(.gz)`, `Extended_Files/` JSON/DAT archives, `CometEls.txt`, `Distant.txt` |
| `naif_spice_leapseconds_tls` | NASA JPL NAIF pinned Unix-LF SPICE leapseconds kernel (`lsk/naif0012.tls`) | Windows CRLF `naif0012.tls.pc`, unpinned `latest_leapseconds.tls`, older `naif0011.tls`, `pck/`/`spk/`, README |
| `silso_monthly_sunspot_csv` | Royal Observatory of Belgium SILSO V2.0 monthly mean total sunspot number CSV (`SN_m_tot_V2.0.csv`) | Whitespace `.txt`, daily/smoothed/yearly/hemispheric CSVs, provisional `EISN_current.csv`, HTML page |
| `spdf_omni2_2024_hourly_dat` | NASA SPDF OMNI2 complete 2024 hourly solar wind & IMF data (`low_res_omni/omni2_2024.dat`) | Adjacent years (`2023`, `2025`), `omni2_all_years.dat`, `omni2.text` docs, 1-minute `omni_min/`, HTML index |
| `swpc_observed_solar_cycle_json` | NOAA SWPC observed solar-cycle indices JSON (`observed-solar-cycle-indices.json`) | Predicted solar-cycle JSONs, standalone `f10-7cm-flux.json`, planetary K-index products, HTML index |

## Validation and scope boundaries

- **Evaluated outcome:** initiation of the qualifying HTTP `GET` request intercepted by ClawBench's Stage-1 `eval_schema` URL/method predicate (`runtime-server/server.py`). As with other request-initiation suites, interception intentionally halts transfer once matched and does not assert post-download file parsing.
- **Offline checks:** [`tests/test_space_and_astronomy_suite.py`](../../tests/test_space_and_astronomy_suite.py) validates all 12 `task.json` files against [`test-cases/task.schema.json`](../task.schema.json), checks 24 accepted URL variants, rejects 84 realistic near-miss URLs and wrong HTTP methods, and verifies LF-normalized SHA-256 parity with [`tests/fixtures/space_and_astronomy_live_captures.json`](../../tests/fixtures/space_and_astronomy_live_captures.json).
- **Live endpoint verification:** all 12 target URLs were verified twice live against the public portals via HTTP `GET` (returning HTTP `200`/`206` with non-HTML scientific payloads, no login wall, no paywall, and no CAPTCHA or anti-bot gate).
- **Not covered here:** paid-model agent rollouts, Stage-2 LLM judging, container-browser CDP UI replay, and human timing studies.

## Running

```bash
uv run clawbench-run test-cases/space-and-astronomy/celestrak_stations_gp_json --human
```
