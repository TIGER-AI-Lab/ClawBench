"""Offline and live-capture checks for the materials-and-metrology suite.

Each task's interceptor predicate must accept the requests a correct
completion issues, reject realistic near-miss requests on the same portal
(wrong editions, polymorphs, superseded potentials, pseudopotential
variants, isotopologues, or export formats), validate against
``test-cases/task.schema.json``, and match the recorded live HTTP captures.
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[1]
SUITE = ROOT / "test-cases" / "materials-and-metrology"
SCHEMA_PATH = ROOT / "test-cases" / "task.schema.json"
CAPTURES = (
    Path(__file__).resolve().parent
    / "fixtures"
    / "materials_and_metrology_live_captures.json"
)

CASES: dict[str, dict[str, list[str]]] = {
    "bipm_si_brochure_9th_en_pdf": {
        "accept": [
            "https://www.bipm.org/documents/20126/41483022/SI-Brochure-9-EN.pdf/2d2b50bf-f2b4-9661-f402-5f9d66e4b507?version=7.0&t=1780410776583&download=true",
            "https://www.bipm.org/documents/20126/41483022/SI-Brochure-9-EN.pdf",
        ],
        "reject": [
            "https://www.bipm.org/documents/20126/41483022/SI-Brochure-9-FR.pdf/bb7be5ff-4b2f-3834-f46a-5b4af3669870?version=7.0&download=true",
            "https://www.bipm.org/documents/20126/41483022/SI-Brochure-9.pdf/fcf090b2-04e6-88cc-1149-c3e029ad8232?version=6.1&download=true",
            "https://www.bipm.org/documents/20126/41483022/SI-Brochure-9-concise-EN.pdf/2fda4656-e236-0fcb-3867-36ca74eea4e3?version=4.1&download=true",
            "https://www.bipm.org/documents/20126/41483022/SI-Brochure-9-App3-EN.pdf/5a878f51-e7c6-9814-c6b8-b94d725b5907?version=2.0&download=true",
            "https://www.bipm.org/documents/20126/41483022/SI-FAQs-EN.pdf/0e5c4a2b-e3c4-d56e-f646-3f6ffee236be?version=2.1&download=true",
            "https://www.bipm.org/documents/20126/41483022/si_brochure_8.pdf/632d85cd-cd9f-cfae-21d2-9ffcfc2bb198?version=1.7&download=true",
            "https://www.bipm.org/en/publications/si-brochure",
        ],
    },
    "cod_silicon_diamond_cif": {
        "accept": [
            "https://www.crystallography.net/cod/9008566.cif",
            "https://crystallography.net/cod/9008566.cif",
        ],
        "reject": [
            "https://www.crystallography.net/cod/9008566.cif@291735",
            "https://www.crystallography.net/cod/9008566.cif@1",
            "https://www.crystallography.net/cod/9008566.html",
            "https://www.crystallography.net/cod/cif/9/00/85/9008566.cif",
            "https://www.crystallography.net/cod/9008565.cif",
            "https://www.crystallography.net/cod/9011998.cif",
            "https://www.crystallography.net/cod/1011097.cif",
        ],
    },
    "hitran_co2_main_partition_sum_txt": {
        "accept": [
            "https://hitran.org/data/Q/q7.txt",
            "https://www.hitran.org/data/Q/q7.txt",
        ],
        "reject": [
            "https://hitran.org/media/molparam.txt",
            "https://hitran.org/data/Q/q1.txt",
            "https://hitran.org/data/Q/q8.txt",
            "https://hitran.org/data/Q/q9.txt",
            "https://hitran.org/data/Q/q10.txt",
            "https://hitran.org/data/Q/q70.txt",
            "https://hitran.org/docs/iso-meta/",
        ],
    },
    "iaea_livechart_co60_ground_state_csv": {
        "accept": [
            "https://www-nds.iaea.org/relnsd/v1/data?fields=ground_states&nuclides=60co",
            "https://www-nds.iaea.org/relnsd/v1/data?nuclides=60co&fields=ground_states",
            "https://www-nds.iaea.org/relnsd/v1/data?fields=ground_states&nuclides=60Co",
        ],
        "reject": [
            "https://www-nds.iaea.org/relnsd/v1/data?fields=decay_rads&nuclides=60co",
            "https://www-nds.iaea.org/relnsd/v1/data?fields=levels&nuclides=60co",
            "https://www-nds.iaea.org/relnsd/v1/data?fields=gammas&nuclides=60co",
            "https://www-nds.iaea.org/relnsd/v1/data?fields=betam&nuclides=60co",
            "https://www-nds.iaea.org/relnsd/v1/data?fields=ground_states&nuclides=59co",
            "https://www-nds.iaea.org/relnsd/v1/data?fields=ground_states&nuclides=60ni",
            "https://www-nds.iaea.org/relnsd/v1/data?fields=ground_states&nuclides=all",
            "https://www-nds.iaea.org/relnsd/v1/data?fields=ground_states&fields=levels&nuclides=60co",
            "https://www-nds.iaea.org/relnsd/v1/data?fields=ground_states&nuclides=60co&rad_types=g",
        ],
    },
    "jpl_spec_carbon_monoxide_cat": {
        "accept": [
            "https://spec.jpl.nasa.gov/ftp/pub/catalog/c028001.cat",
        ],
        "reject": [
            "https://spec.jpl.nasa.gov/ftp/pub/catalog/doc/d028001.pdf",
            "https://spec.jpl.nasa.gov/ftp/pub/catalog/doc/d028001.cat",
            "https://spec.jpl.nasa.gov/ftp/pub/catalog/c029001.cat",
            "https://spec.jpl.nasa.gov/ftp/pub/catalog/c030001.cat",
            "https://spec.jpl.nasa.gov/ftp/pub/catalog/c028002.cat",
            "https://spec.jpl.nasa.gov/ftp/pub/catalog/c028003.cat",
            "https://spec.jpl.nasa.gov/ftp/pub/catalog/catdir.html",
        ],
    },
    "materialscloud_sssp_130_pbe_precision_json": {
        "accept": [
            "https://archive.materialscloud.org/records/rcyfm-68h65/files/SSSP_1.3.0_PBE_precision.json?download=1",
            "https://archive.materialscloud.org/api/records/rcyfm-68h65/files/SSSP_1.3.0_PBE_precision.json/content",
        ],
        "reject": [
            "https://archive.materialscloud.org/records/rcyfm-68h65/files/SSSP_1.3.0_PBE_efficiency.json?download=1",
            "https://archive.materialscloud.org/records/rcyfm-68h65/files/SSSP_1.3.0_PBEsol_precision.json?download=1",
            "https://archive.materialscloud.org/records/rcyfm-68h65/files/SSSP_1.3.0_PBE_precision.tar.gz?download=1",
            "https://archive.materialscloud.org/records/rcyfm-68h65/files/SSSP_1.2.1_PBE_precision.json?download=1",
            "https://archive.materialscloud.org/records/rcyfm-68h65/files/SSSP_1.1.2_PBE_precision.json?download=1",
            "https://archive.materialscloud.org/records/rcyfm-68h65/preview/SSSP_1.3.0_PBE_precision.json?include_deleted=0",
            "https://archive.materialscloud.org/records/rcyfm-68h65/files/SSSP_1.3.0_PBE_precision.json",
        ],
    },
    "nist_codata_2022_constants_ascii": {
        "accept": [
            "https://physics.nist.gov/cuu/Constants/Table/allascii.txt",
        ],
        "reject": [
            "https://physics.nist.gov/cuu/Constants/ArchiveASCII/allascii_2018.txt",
            "https://physics.nist.gov/cuu/Constants/ArchiveASCII/allascii_2014.txt",
            "https://physics.nist.gov/cuu/Constants/ArchiveASCII/allascii_2010.txt",
            "https://physics.nist.gov/cuu/pdf/wall_2022.pdf",
            "https://physics.nist.gov/cuu/pdf/wallet_2022.pdf",
            "https://physics.nist.gov/cgi-bin/cuu/Category?view=html&All+values.x=70&All+values.y=12",
            "https://physics.nist.gov/cuu/Constants/ArchiveASCII/corrcoef2018",
        ],
    },
    "nist_ipr_mendelev_fe2_eam_fs": {
        "accept": [
            "https://www.ctcms.nist.gov/potentials/Download/2003--Mendelev-M-I-Han-S-Srolovitz-D-J-et-al--Fe-2/3/Fe_2.eam.fs",
        ],
        "reject": [
            "https://www.ctcms.nist.gov/potentials/Download/2003--Mendelev-M-I-Han-S-Srolovitz-D-J-et-al--Fe-2/1/Fe_2.eam.fs",
            "https://www.ctcms.nist.gov/potentials/Download/2003--Mendelev-M-I-Han-S-Srolovitz-D-J-et-al--Fe-2/2/Fe_2.eam",
            "https://www.ctcms.nist.gov/potentials/Download/2003--Mendelev-M-I-Han-S-Srolovitz-D-J-et-al--Fe-2/3/Fe_2.eam",
            "https://www.ctcms.nist.gov/potentials/Download/2003--Mendelev-M-I-Han-S-Srolovitz-D-J-et-al--Fe-4/1/Fe_4.eam.fs",
            "https://www.ctcms.nist.gov/potentials/Download/2003--Mendelev-M-I-Han-S-Srolovitz-D-J-et-al--Fe-5/1/Fe_5.eam.fs",
            "https://www.ctcms.nist.gov/potentials/entry/2003--Mendelev-M-I-Han-S-Srolovitz-D-J-et-al--Fe-2/MO_856295952425.html",
            "https://www.ctcms.nist.gov/potentials/entry/2003--Mendelev-M-I-Han-S-Srolovitz-D-J-et-al--Fe-2/",
        ],
    },
    "nist_janaf_alpha_alumina_txt": {
        "accept": [
            "https://janaf.nist.gov/tables/Al-096.txt",
        ],
        "reject": [
            "https://janaf.nist.gov/tables/Al-096.html",
            "https://janaf.nist.gov/tables/Al-097.txt",
            "https://janaf.nist.gov/tables/Al-098.txt",
            "https://janaf.nist.gov/tables/Al-099.txt",
            "https://janaf.nist.gov/tables/Al-100.txt",
            "https://janaf.nist.gov/tables/Al-095.txt",
            "https://janaf.nist.gov/tables/Al-index.html",
        ],
    },
    "pseudodojo_copper_pbe_standard_psp8": {
        "accept": [
            "https://www.pseudo-dojo.org/pseudos/nc-sr-04_pbe_standard/Cu.psp8.gz",
            "https://pseudo-dojo.org/pseudos/nc-sr-04_pbe_standard/Cu.psp8.gz",
        ],
        "reject": [
            "https://www.pseudo-dojo.org/pseudos/nc-sr-04_pbe_stringent/Cu.psp8.gz",
            "https://www.pseudo-dojo.org/pseudos/nc-sr-04_pbesol_standard/Cu.psp8.gz",
            "https://www.pseudo-dojo.org/pseudos/nc-sr-04_pw_standard/Cu.psp8.gz",
            "https://www.pseudo-dojo.org/pseudos/nc-fr-04_pbe_standard/Cu.psp8.gz",
            "https://www.pseudo-dojo.org/pseudos/nc-sr-04_pbe_standard/Cu.upf.gz",
            "https://www.pseudo-dojo.org/pseudos/nc-sr-04_pbe_standard/Cu.html",
            "https://www.pseudo-dojo.org/pseudos/nc-sr-04_pbe_standard_psp8.tgz",
            "https://www.pseudo-dojo.org/pseudos/nc-sr-04_pbe_standard/Ni.psp8.gz",
            "https://www.pseudo-dojo.org/pseudos/nc-sr-04_pbe_standard/Zn.psp8.gz",
        ],
    },
    "qe_pslibrary_si_pbe_paw_upf": {
        "accept": [
            "https://pseudopotentials.quantum-espresso.org/upf_files/Si.pbe-n-kjpaw_psl.1.0.0.UPF",
        ],
        "reject": [
            "https://pseudopotentials.quantum-espresso.org/upf_files/Si.pbe-nl-kjpaw_psl.1.0.0.UPF",
            "https://pseudopotentials.quantum-espresso.org/upf_files/Si.pbe-n-rrkjus_psl.1.0.0.UPF",
            "https://pseudopotentials.quantum-espresso.org/upf_files/Si.pbesol-n-kjpaw_psl.1.0.0.UPF",
            "https://pseudopotentials.quantum-espresso.org/upf_files/Si.rel-pbe-n-kjpaw_psl.1.0.0.UPF",
            "https://pseudopotentials.quantum-espresso.org/upf_files/Si.pbe-n-kjpaw_psl.0.1.UPF",
            "https://pseudopotentials.quantum-espresso.org/upf_files/Ge.pbe-n-kjpaw_psl.1.0.0.UPF",
            "https://pseudopotentials.quantum-espresso.org/legacy_tables/ps-library/si",
        ],
    },
    "refractiveindex_fused_silica_malitson_yml": {
        "accept": [
            "https://refractiveindex.info/database/data/main/SiO2/nk/Malitson.yml",
            "https://www.refractiveindex.info/database/data/main/SiO2/nk/Malitson.yml",
        ],
        "reject": [
            "https://refractiveindex.info/data_csv.php?datafile=database/data/main/SiO2/nk/Malitson.yml",
            "https://refractiveindex.info/data_txt.php?datafile=database/data/main/SiO2/nk/Malitson.yml",
            "https://refractiveindex.info/data_expressions.php?datafile=database/data/main/SiO2/nk/Malitson.yml",
            "https://refractiveindex.info/database/data/main/SiO2/nk/Gao.yml",
            "https://refractiveindex.info/database/data/main/SiO2/nk/Lemarchand.yml",
            "https://refractiveindex.info/database/data/main/SiO2/nk/Rodriguez-de_Marcos.yml",
            "https://refractiveindex.info/?shelf=main&book=SiO2&page=Malitson",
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
        assert cap["http_status"] == 200, f"non-200 status for {name}"
        assert cap["content_bytes"] > 0, f"empty payload for {name}"
        assert re.fullmatch(r"[0-9a-f]{64}", cap["payload_sha256"]), name
        assert cap["entry_url"].startswith("https://"), name
        assert cap["captured_at_utc"].endswith("Z"), name
        assert matches(load(name), cap["url"], cap["method"]), name
