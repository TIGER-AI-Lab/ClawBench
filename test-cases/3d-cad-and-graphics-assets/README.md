# 3D, CAD, shader, and graphics standards asset workflows

This proposed category contains 10 public-portal request-initiation workflows spanning open 3D asset pipelines, physically based rendering (PBR) material databases, HDRI lighting libraries, shader and scene-graph schemas (MaterialX, OpenUSD, glTF 2.0 PBR extensions, X3D 4.0), Khronos graphics API registries, canonical 3D scanning archives, and biomedical 3D printing repositories. Released V1/V2 corpora and framework code are unchanged.

Each institution exposes the requested machine-readable specification or asset directly beside plausible near-misses on the same repository or portal: binary GLB beside multi-file glTF or KTX/BasisU variants; OpenEXR `.exr` HDRI maps beside Radiance `.hdr`, higher resolutions, or non-Pure-Sky sibling captures; MaterialX `standard_surface.mtlx` beside `open_pbr_surface.mtlx` or `gltf_pbr.mtlx`; OpenUSD `release` branch `usdGeom/schema.usda` beside `dev` or `usdShade`/`usdLux` schemas; core OpenGL `gl.xml` beside `glx.xml`/`wgl.xml`/`egl.xml`; and X3D `4.0` XML Schema beside `3.3`, DTD, or JSON Schema exports.

| Workflow | Target artifact | Key near-misses excluded |
|---|---|---|
| `ambientcg_bricks059_download_json` | ambientCG v2 JSON for `Bricks059` with `include=downloadData` | Omitted `include`, `imageData`/`tagData`, adjacent IDs (`Bricks058`, `Bricks059A`), HTML viewer |
| `aswf_materialx_standard_surface_mtlx` | ASWF MaterialX `standard_surface.mtlx` (`main` branch) | `open_pbr_surface.mtlx`, `gltf_pbr.mtlx`, `usd_preview_surface.mtlx`, `stdlib_defs.mtlx`, HTML blob |
| `khronos_gltf_iridescent_dish_glb` | Khronos `glTF-Sample-Assets` *Iridescent Dish With Olives* `glTF-Binary` `.glb` | Multi-file `glTF`, `glTF-KTX-BasisU`, `.bin`, legacy `glTF-Sample-Models`, sibling models, HTML blob |
| `khronos_opengl_registry_gl_xml` | Khronos Registry core OpenGL `OpenGL/xml/gl.xml` | `glx.xml`, `wgl.xml`, `egl.xml`, C headers (`glcorearb.h`), Vulkan registry, HTML index |
| `nih_3d_biomacromolecule_entry_json` | NIH 3D API JSON entry for PanDDA SARS-CoV-2 Mpro-Z1271660837 (`3DPX-013250`) | HTML entry page, `/api/entries` list/search, adjacent IDs (`3DPX-013251`, `3DPX-000001`), sub-paths |
| `physicallybased_v2_materials_json` | PhysicallyBased API v2 measured PBR materials JSON (`/v2/materials`) | `/v1/materials`, `/v2/cameras`, `/v2/lights`, single-material path, query strings, HTML frontend |
| `pixar_openusd_usdgeom_schema_usda` | Pixar OpenUSD `release` branch `usdGeom/schema.usda` | `dev` branch, `generatedSchema.usda`, `usdShade`/`usdLux`/`usdPhysics`/`usdSkel`, HTML blob |
| `polyhaven_kloofendal_puresky_1k_exr` | Poly Haven 1K OpenEXR HDRI `kloofendal_48d_partly_cloudy_puresky_1k.exr` | Radiance `.hdr`, `2k`/`4k`/`8k`, non-Pure-Sky Kloofendal HDRI, metadata API JSON, HTML page |
| `stanford_bunny_3d_scan_tar_gz` | Stanford 3D Scanning Repository `bunny.tar.gz` | `dragon_recon.tar.gz`, `happy_recon.tar.gz`, `lucy.tar.gz`, `Armadillo.ply.gz`, HTML index |
| `web3d_x3d_4_0_xml_schema_xsd` | Web3D Consortium ISO/IEC 19776-1 X3D 4.0 XML Schema (`x3d-4.0.xsd`) | `x3d-3.3.xsd`, `x3d-3.2.xsd`, `x3d-4.0.dtd`, JSON Schema, changelog, HTML documentation |

## Validation and scope boundaries

- **Evaluated outcome:** initiation of the qualifying HTTP `GET` request intercepted by ClawBench's Stage-1 `eval_schema` URL/method predicate (`runtime-server/server.py`). As with other request-initiation suites, interception intentionally halts transfer once matched and does not assert post-download file parsing.
- **Offline checks:** [`tests/test_3d_cad_and_graphics_assets_suite.py`](../../tests/test_3d_cad_and_graphics_assets_suite.py) validates all 10 `task.json` files against [`test-cases/task.schema.json`](../task.schema.json), checks 17 accepted URL variants, rejects 70 realistic near-miss URLs and wrong HTTP methods, and verifies LF-normalized SHA-256 parity with [`tests/fixtures/3d_cad_and_graphics_assets_live_captures.json`](../../tests/fixtures/3d_cad_and_graphics_assets_live_captures.json).
- **Live endpoint verification:** all 10 target URLs were verified twice live against the public institutional portals via HTTP `GET` (returning HTTP `200`/`206` with non-HTML structured or binary payloads, no login wall, no paywall, and no CAPTCHA or anti-bot gate).
- **Not covered here:** paid-model agent rollouts, Stage-2 LLM judging, container-browser CDP UI replay, and human timing studies.

## Running

```bash
uv run clawbench-run test-cases/3d-cad-and-graphics-assets/khronos_gltf_iridescent_dish_glb --human
```
