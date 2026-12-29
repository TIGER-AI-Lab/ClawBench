# Geospatial and Earth observation retrieval workflows

This proposed category contains 10 public-portal request-initiation workflows across satellite STAC catalogs, digital elevation models, cartographic vector baselines, geodetic coordinate reference systems, vertical geoid grids, administrative boundaries, OpenStreetMap regional extracts, and open geospatial data specifications. Released V1/V2 corpora and framework code are unchanged.

Each portal places the requested artifact beside plausible near-misses on the same directory, catalog, or entry page: 30 m vs. 90 m Copernicus DEM collections, Landsat Level-2 Surface Reflectance vs. Surface Temperature or Level-1 collections, HLS Sentinel-2 (`HLSS30_2.0`) vs. Landsat (`HLSL30_2.0`), `1:50m` vs. `1:10m`/`1:110m` Natural Earth coastlines, UTM zone 10N vs. 10S or PROJ.4 strings, CONUS vs. Puerto Rico/USVI or legacy GEOID12B geoid grids, `ADM1` vs. `ADM0`/`ADM2` boundaries, `.osm.pbf` vs. `.osm.bz2`/Shapefile extracts, and versioned STAC/GeoParquet schemas.

| Workflow | Target artifact | Key near-misses excluded |
|---|---|---|
| `earthsearch_cop_dem_glo30_stac_json` | Element 84 Earth Search v1 `cop-dem-glo-30` STAC Collection JSON | 90 m `cop-dem-glo-90`, Sentinel-2/Landsat collections, `/collections` list, `/items` |
| `geoboundaries_jpn_adm1_json` | geoBoundaries current `gbOpen/JPN/ADM1/` JSON metadata | `ADM0`, `ADM2`, `gbHumanitarian`, `gbAuthoritative`, neighboring countries, `ALL/ADM1` |
| `geofabrik_monaco_osm_pbf` | Geofabrik Europe `monaco-latest.osm.pbf` binary extract | `.osm.bz2`, `-free.shp.zip`, `.poly`, `.md5`, `andorra-latest.osm.pbf`, `europe-latest.osm.pbf` |
| `geoparquet_v110_schema_json` | GeoParquet `v1.1.0/schema.json` specification schema | `v1.0.0/schema.json`, `v1.0.0-beta.1/schema.json`, metadata examples, HTML docs |
| `nasa_cmr_hlss30_v2_stac_json` | NASA Earthdata CMR-STAC `LPCLOUD/collections/HLSS30_2.0` JSON | Landsat `HLSL30_2.0`, `ASTGTM_003`, `MOD09GA_061`, `/collections` root, `/items` |
| `natural_earth_50m_coastline_zip` | Natural Earth `1:50m` Physical `ne_50m_coastline.zip` | `10m`/`110m` coastlines, `ne_50m_land.zip`, `ne_50m_ocean.zip`, Cultural boundaries |
| `proj_cdn_us_geoid18_conus_tif` | PROJ CDN NOAA US GEOID18 CONUS `us_noaa_g2018u0.tif` | Puerto Rico/USVI `us_noaa_g2018p0.tif`, `us_noaa_g2012bu0.tif`, `geoid09`, `files.geojson` |
| `spatialref_epsg32610_prettywkt_txt` | SpatialReference.org `EPSG:32610` `prettywkt.txt` | `proj4.txt`, `esriwkt.txt`, `projjson.json`, `ogcwkt/`, UTM 10S (`32710`), UTM 11N (`32611`) |
| `stac_v100_item_schema_json` | STAC `v1.0.0` `item-spec/json-schema/item.json` | `collection.json`, `catalog.json`, `basics.json`, `v1.1.0`/`v0.9.0`, HTML docs |
| `usgs_landsat_c2l2_sr_stac_json` | USGS LandsatLook `landsat-c2l2-sr` STAC Collection JSON | `landsat-c2l1`, `landsat-c2l2-st`, `landsat-c2l2alb-sr`, `landsat-c2l3-ba`, `/collections`, `/items` |

## Validation and scope boundaries

- **Evaluated outcome:** initiation of the qualifying HTTP `GET` request intercepted by ClawBench's Stage-1 CDP `Fetch.requestPaused` handler (`runtime-server/server.py`). As with other request-initiation suites, interception intentionally halts the network transfer once matched and does not assert post-download file extraction.
- **Offline checks:** [`tests/test_geospatial_and_earth_observation_suite.py`](../../tests/test_geospatial_and_earth_observation_suite.py) validates all 10 `task.json` files against [`test-cases/task.schema.json`](../task.schema.json), checks 17 accepted URL variants, rejects 63 near-miss URLs and wrong HTTP methods, and verifies LF-normalized SHA-256 parity with [`tests/fixtures/geospatial_and_earth_observation_live_captures.json`](../../tests/fixtures/geospatial_and_earth_observation_live_captures.json).
- **Live endpoint verification:** all 10 target URLs were verified twice live via HTTP `GET` (`200`/`206` non-HTML geospatial/structured payloads across `application/json`, `application/zip`, `application/octet-stream`, `image/tiff`, and `text/plain`) with zero login, payment, CAPTCHA, or anti-bot gates.
- **Not covered here:** paid-model agent rollouts, Stage-2 LLM judging, and human timing studies.

## Running

```bash
uv run clawbench-run test-cases/geospatial-and-earth-observation/natural_earth_50m_coastline_zip --human
```
