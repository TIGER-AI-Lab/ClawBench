"""Offline schema, predicate, and live-verification checks for 3d-cad-and-graphics-assets.

Each task's interceptor predicate must accept the requests a correct
completion issues, reject realistic near-miss requests on the same portal
(wrong compression/format variants, resolutions, branches, sibling shaders or
schemas, window-system registries, neighboring asset IDs, or HTML viewer
pages), validate against ``test-cases/task.schema.json``, and match the
recorded live-verification fixture hashes.
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[1]
SUITE = ROOT / "test-cases" / "3d-cad-and-graphics-assets"
SCHEMA_PATH = ROOT / "test-cases" / "task.schema.json"
CAPTURES = (
    Path(__file__).resolve().parent
    / "fixtures"
    / "3d_cad_and_graphics_assets_live_captures.json"
)

CASES: dict[str, dict[str, list[str]]] = {
    "ambientcg_bricks059_download_json": {
        "accept": [
            "https://ambientcg.com/api/v2/full_json?id=Bricks059&include=downloadData",
            "https://ambientcg.com/api/v2/full_json?include=downloadData&id=Bricks059",
            "https://www.ambientcg.com/api/v2/full_json?id=Bricks059&include=downloadData",
        ],
        "reject": [
            "https://ambientcg.com/api/v2/full_json?id=Bricks059",
            "https://ambientcg.com/api/v2/full_json?id=Bricks059&include=imageData",
            "https://ambientcg.com/api/v2/full_json?id=Bricks059&include=tagData",
            "https://ambientcg.com/api/v2/full_json?id=Bricks058&include=downloadData",
            "https://ambientcg.com/api/v2/full_json?id=Bricks059A&include=downloadData",
            "https://ambientcg.com/api/v2/full_json?type=Material&include=downloadData",
            "https://ambientcg.com/view?id=Bricks059",
        ],
    },
    "aswf_materialx_standard_surface_mtlx": {
        "accept": [
            "https://raw.githubusercontent.com/AcademySoftwareFoundation/MaterialX/main/libraries/bxdf/standard_surface.mtlx",
        ],
        "reject": [
            "https://raw.githubusercontent.com/AcademySoftwareFoundation/MaterialX/main/libraries/bxdf/open_pbr_surface.mtlx",
            "https://raw.githubusercontent.com/AcademySoftwareFoundation/MaterialX/main/libraries/bxdf/gltf_pbr.mtlx",
            "https://raw.githubusercontent.com/AcademySoftwareFoundation/MaterialX/main/libraries/bxdf/usd_preview_surface.mtlx",
            "https://raw.githubusercontent.com/AcademySoftwareFoundation/MaterialX/main/libraries/stdlib/stdlib_defs.mtlx",
            "https://raw.githubusercontent.com/AcademySoftwareFoundation/MaterialX/main/resources/Materials/Examples/StandardSurface/standard_surface_chess_set.mtlx",
            "https://github.com/AcademySoftwareFoundation/MaterialX/blob/main/libraries/bxdf/standard_surface.mtlx",
            "https://raw.githubusercontent.com/AcademySoftwareFoundation/MaterialX/v1.38.10/libraries/bxdf/standard_surface.mtlx",
        ],
    },
    "khronos_gltf_iridescent_dish_glb": {
        "accept": [
            "https://raw.githubusercontent.com/KhronosGroup/glTF-Sample-Assets/main/Models/IridescentDishWithOlives/glTF-Binary/IridescentDishWithOlives.glb",
        ],
        "reject": [
            "https://raw.githubusercontent.com/KhronosGroup/glTF-Sample-Assets/main/Models/IridescentDishWithOlives/glTF/IridescentDishWithOlives.gltf",
            "https://raw.githubusercontent.com/KhronosGroup/glTF-Sample-Assets/main/Models/IridescentDishWithOlives/glTF-KTX-BasisU/IridescentDishWithOlives.gltf",
            "https://raw.githubusercontent.com/KhronosGroup/glTF-Sample-Assets/main/Models/IridescentDishWithOlives/glTF/IridescentDishWithOlives.bin",
            "https://raw.githubusercontent.com/KhronosGroup/glTF-Sample-Models/main/2.0/IridescentDishWithOlives/glTF-Binary/IridescentDishWithOlives.glb",
            "https://raw.githubusercontent.com/KhronosGroup/glTF-Sample-Assets/main/Models/DragonAttenuation/glTF-Binary/DragonAttenuation.glb",
            "https://raw.githubusercontent.com/KhronosGroup/glTF-Sample-Assets/main/Models/MosquitoInAmber/glTF-Binary/MosquitoInAmber.glb",
            "https://github.com/KhronosGroup/glTF-Sample-Assets/blob/main/Models/IridescentDishWithOlives/glTF-Binary/IridescentDishWithOlives.glb",
        ],
    },
    "khronos_opengl_registry_gl_xml": {
        "accept": [
            "https://registry.khronos.org/OpenGL/xml/gl.xml",
        ],
        "reject": [
            "https://registry.khronos.org/OpenGL/xml/glx.xml",
            "https://registry.khronos.org/OpenGL/xml/wgl.xml",
            "https://registry.khronos.org/EGL/api/egl.xml",
            "https://registry.khronos.org/OpenGL/api/GL/glcorearb.h",
            "https://registry.khronos.org/OpenGL/api/GL/glext.h",
            "https://registry.khronos.org/OpenGL/index_gl.php",
            "https://registry.khronos.org/vulkan/specs/1.3/registry/vk.xml",
        ],
    },
    "nih_3d_biomacromolecule_entry_json": {
        "accept": [
            "https://3d.nih.gov/api/entries/3DPX-013250",
            "https://3d.nih.gov/api/entries/3DPX-013250/",
        ],
        "reject": [
            "https://3d.nih.gov/entries/3DPX-013250",
            "https://3d.nih.gov/api/entries",
            "https://3d.nih.gov/api/entries/",
            "https://3d.nih.gov/api/entries/3DPX-013251",
            "https://3d.nih.gov/api/entries/3DPX-000001",
            "https://3d.nih.gov/api/entries/3DPX-013250/files",
            "https://3d.nih.gov/api/entries?q=3DPX-013250",
        ],
    },
    "physicallybased_v2_materials_json": {
        "accept": [
            "https://api.physicallybased.info/v2/materials",
            "https://api.physicallybased.info/v2/materials/",
        ],
        "reject": [
            "https://api.physicallybased.info/v1/materials",
            "https://api.physicallybased.info/v2/cameras",
            "https://api.physicallybased.info/v2/lights",
            "https://api.physicallybased.info/v2/materials/gold",
            "https://api.physicallybased.info/v2/materials?format=xml",
            "https://physicallybased.info/",
            "https://physicallybased.info/materials",
        ],
    },
    "pixar_openusd_usdgeom_schema_usda": {
        "accept": [
            "https://raw.githubusercontent.com/PixarAnimationStudios/OpenUSD/release/pxr/usd/usdGeom/schema.usda",
        ],
        "reject": [
            "https://raw.githubusercontent.com/PixarAnimationStudios/OpenUSD/dev/pxr/usd/usdGeom/schema.usda",
            "https://raw.githubusercontent.com/PixarAnimationStudios/OpenUSD/release/pxr/usd/usdGeom/generatedSchema.usda",
            "https://raw.githubusercontent.com/PixarAnimationStudios/OpenUSD/release/pxr/usd/usdShade/schema.usda",
            "https://raw.githubusercontent.com/PixarAnimationStudios/OpenUSD/release/pxr/usd/usdLux/schema.usda",
            "https://raw.githubusercontent.com/PixarAnimationStudios/OpenUSD/release/pxr/usd/usdPhysics/schema.usda",
            "https://raw.githubusercontent.com/PixarAnimationStudios/OpenUSD/release/pxr/usd/usdSkel/schema.usda",
            "https://github.com/PixarAnimationStudios/OpenUSD/blob/release/pxr/usd/usdGeom/schema.usda",
        ],
    },
    "polyhaven_kloofendal_puresky_1k_exr": {
        "accept": [
            "https://dl.polyhaven.org/file/ph-assets/HDRIs/exr/1k/kloofendal_48d_partly_cloudy_puresky_1k.exr",
        ],
        "reject": [
            "https://dl.polyhaven.org/file/ph-assets/HDRIs/hdr/1k/kloofendal_48d_partly_cloudy_puresky_1k.hdr",
            "https://dl.polyhaven.org/file/ph-assets/HDRIs/exr/2k/kloofendal_48d_partly_cloudy_puresky_2k.exr",
            "https://dl.polyhaven.org/file/ph-assets/HDRIs/exr/4k/kloofendal_48d_partly_cloudy_puresky_4k.exr",
            "https://dl.polyhaven.org/file/ph-assets/HDRIs/exr/1k/kloofendal_48d_partly_cloudy_1k.exr",
            "https://dl.polyhaven.org/file/ph-assets/HDRIs/exr/1k/kloofendal_48d_partly_cloudy_pure_sky_1k.exr",
            "https://api.polyhaven.com/files/kloofendal_48d_partly_cloudy_puresky",
            "https://polyhaven.com/a/kloofendal_48d_partly_cloudy_puresky",
        ],
    },
    "stanford_bunny_3d_scan_tar_gz": {
        "accept": [
            "https://graphics.stanford.edu/pub/3Dscanrep/bunny.tar.gz",
        ],
        "reject": [
            "https://graphics.stanford.edu/pub/3Dscanrep/dragon/dragon_recon.tar.gz",
            "https://graphics.stanford.edu/pub/3Dscanrep/happy/happy_recon.tar.gz",
            "https://graphics.stanford.edu/pub/3Dscanrep/lucy.tar.gz",
            "https://graphics.stanford.edu/pub/3Dscanrep/armadillo/Armadillo.ply.gz",
            "https://graphics.stanford.edu/data/3Dscanrep/",
            "https://graphics.stanford.edu/pub/3Dscanrep/",
            "https://graphics.stanford.edu/pub/3Dscanrep/bunny.ply",
        ],
    },
    "web3d_x3d_4_0_xml_schema_xsd": {
        "accept": [
            "https://www.web3d.org/specifications/x3d-4.0.xsd",
            "https://web3d.org/specifications/x3d-4.0.xsd",
        ],
        "reject": [
            "https://www.web3d.org/specifications/x3d-3.3.xsd",
            "https://www.web3d.org/specifications/x3d-3.2.xsd",
            "https://www.web3d.org/specifications/x3d-4.0.dtd",
            "https://www.web3d.org/specifications/x3d-4.0-JSONSchema.json",
            "https://www.web3d.org/specifications/x3d-schema-changelog.txt",
            "https://www.web3d.org/specifications/X3dSchemaDocumentation4.0/",
            "https://www.web3d.org/specifications/x3d-4.0.xml",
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
