"""Offline and live-capture checks for the scientific-databases suite.

Each task's interceptor predicate must accept the requests a correct
completion issues, reject realistic near-miss requests on the same portal
(wrong stereoisomers, assemblies, archive versions, organisms, or export
formats), validate against ``test-cases/task.schema.json``, and match the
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
SUITE = ROOT / "test-cases" / "scientific-databases"
SCHEMA_PATH = ROOT / "test-cases" / "task.schema.json"
CAPTURES = (
    Path(__file__).resolve().parent
    / "fixtures"
    / "scientific_databases_live_captures.json"
)

CASES: dict[str, dict[str, list[str]]] = {
    "chebi_enantiomer_molfile": {
        "accept": [
            "https://www.ebi.ac.uk/chebi/backend/api/public/molfile/42111",
            "https://www.ebi.ac.uk/chebi/backend/api/public/molfile/42111/",
        ],
        "reject": [
            "https://www.ebi.ac.uk/chebi/backend/api/public/molfile/422",
            "https://www.ebi.ac.uk/chebi/backend/api/public/molfile/24996",
            "https://www.ebi.ac.uk/chebi/backend/api/public/molfile/16004",
            "https://www.ebi.ac.uk/chebi/backend/api/public/molfile/421110",
            "https://www.ebi.ac.uk/chebi/CHEBI:42111",
            "https://www.ebi.ac.uk/chebi/downloads",
        ],
    },
    "ena_annotated_embl_flatfile": {
        "accept": [
            "https://www.ebi.ac.uk/ena/browser/api/embl/MN908947.3?download=true",
            "https://www.ebi.ac.uk/ena/browser/api/embl/MN908947?download=true",
        ],
        "reject": [
            "https://www.ebi.ac.uk/ena/browser/api/embl/MN908947.3?lineLimit=1000",
            "https://www.ebi.ac.uk/ena/browser/api/embl/MN908947.3",
            "https://www.ebi.ac.uk/ena/browser/api/fasta/MN908947.3?download=true",
            "https://www.ebi.ac.uk/ena/browser/api/xml/MN908947.3?download=true",
            "https://www.ebi.ac.uk/ena/browser/api/embl/MN908947.2?download=true",
            "https://www.ebi.ac.uk/ena/browser/api/embl/NC_045512.2?download=true",
        ],
    },
    "jaspar_archived_motif_meme": {
        "accept": [
            "https://jaspar.elixir.no/api/v1/matrix/MA0139.1.meme",
            "https://jaspar.elixir.no/api/v1/matrix/MA0139.1.meme/",
        ],
        "reject": [
            "https://jaspar.elixir.no/api/v1/matrix/MA0139.2.meme",
            "https://jaspar.elixir.no/api/v1/matrix/MA0139.3.meme",
            "https://jaspar.elixir.no/api/v1/matrix/MA0139.1.jaspar",
            "https://jaspar.elixir.no/api/v1/matrix/MA0139.1.transfac",
            "https://jaspar.elixir.no/download/pfm/MA0139.1.pfm",
            "https://jaspar.elixir.no/download/data/2026/sites/MA0139.1.sites",
            "https://jaspar.elixir.no/api/v1/matrix/MA0139/versions.meme",
        ],
    },
    "kegg_human_tca_kgml": {
        "accept": [
            "https://www.kegg.jp/kegg-bin/download?entry=hsa00020&format=kgml",
            "https://www.kegg.jp/kegg-bin/download?format=kgml&entry=hsa00020",
            "https://www.genome.jp/kegg-bin/download?entry=hsa00020&format=kgml",
        ],
        "reject": [
            "https://www.kegg.jp/kegg-bin/download?entry=map00020&format=kgml",
            "https://www.kegg.jp/kegg-bin/download?entry=ko00020&format=kgml",
            "https://www.kegg.jp/kegg-bin/download?entry=mmu00020&format=kgml",
            "https://www.kegg.jp/kegg-bin/download?entry=hsa00010&format=kgml",
            "https://www.kegg.jp/kegg-bin/download?entry=hsa00020&format=json",
            "https://www.kegg.jp/entry/hsa00020",
            "https://www.kegg.jp/pathway/hsa00020#downloadImage1x",
        ],
    },
    "lipidmaps_oxysterol_sdf": {
        "accept": [
            "https://lipidmaps.org/databases/lmsd/LMST01010018?format=sdf",
            "https://www.lipidmaps.org/databases/lmsd/LMST01010018?format=sdf",
        ],
        "reject": [
            "https://lipidmaps.org/databases/lmsd/LMST01010018?format=mdlmol",
            "https://lipidmaps.org/databases/lmsd/LMST01010018?format=csv",
            "https://lipidmaps.org/databases/lmsd/LMST01010018?format=tsv",
            "https://lipidmaps.org/databases/lmsd/LMST01010001?format=sdf",
            "https://lipidmaps.org/databases/lmsd/LMST01010019?format=sdf",
            "https://www.lipidmaps.org/databases/lmsd/LMST01010018",
        ],
    },
    "nist_webbook_liquid_ir_jcamp": {
        "accept": [
            "https://webbook.nist.gov/cgi/cbook.cgi?JCAMP=C71432&Index=28&Type=IR",
            "https://webbook.nist.gov/cgi/cbook.cgi?JCAMP=C71432&Index=28&Type=IR&Units=SI",
            "https://webbook.nist.gov/cgi/cbook.cgi?Type=IR&Index=28&JCAMP=C71432",
        ],
        "reject": [
            "https://webbook.nist.gov/cgi/cbook.cgi?JCAMP=C71432&Index=0&Type=IR",
            "https://webbook.nist.gov/cgi/cbook.cgi?JCAMP=C71432&Index=1&Type=IR",
            "https://webbook.nist.gov/cgi/cbook.cgi?JCAMP=C71432&Index=2&Type=IR",
            "https://webbook.nist.gov/cgi/cbook.cgi?JCAMP=C71432&Index=280&Type=IR",
            "https://webbook.nist.gov/cgi/cbook.cgi?JCAMP=C71432&Index=28&Type=Mass",
            "https://webbook.nist.gov/cgi/cbook.cgi?JCAMP=C71432&Index=28&Type=UVVis",
            "https://webbook.nist.gov/cgi/cbook.cgi?JCAMP=C1076433&Index=28&Type=IR",
            "https://webbook.nist.gov/cgi/cbook.cgi?Str2File=C71432",
            "https://webbook.nist.gov/cgi/cbook.cgi?ID=C71432&Units=SI&Type=IR-SPEC&Index=28",
            "https://webbook.nist.gov/cgi/cbook.cgi?JCAMP=C71432&Index=28&Index=2&Type=IR",
        ],
    },
    "obofoundry_go_basic_obo": {
        "accept": [
            "https://purl.obolibrary.org/obo/go/go-basic.obo",
            "http://purl.obolibrary.org/obo/go/go-basic.obo",
        ],
        "reject": [
            "https://purl.obolibrary.org/obo/go.obo",
            "https://purl.obolibrary.org/obo/go.owl",
            "https://purl.obolibrary.org/obo/go.json",
            "https://purl.obolibrary.org/obo/go/go-base.owl",
            "https://purl.obolibrary.org/obo/go/extensions/go-plus.owl",
            "https://purl.obolibrary.org/obo/go/extensions/go-plus.json",
        ],
    },
    "physionet_mitbih_reference_annotations": {
        "accept": [
            "https://physionet.org/files/mitdb/1.0.0/100.atr?download",
            "https://physionet.org/files/mitdb/1.0.0/100.atr?download=1",
        ],
        "reject": [
            "https://physionet.org/files/mitdb/1.0.0/100.atr",
            "https://physionet.org/content/mitdb/1.0.0/100.atr",
            "https://physionet.org/files/mitdb/1.0.0/100.dat?download",
            "https://physionet.org/files/mitdb/1.0.0/100.hea?download",
            "https://physionet.org/files/mitdb/1.0.0/101.atr?download",
            "https://physionet.org/files/mitdb/1.0.0/x_mitdb/x_100.atr?download",
            "https://physionet.org/static/published-projects/mitdb/mit-bih-arrhythmia-database-1.0.0.zip",
        ],
    },
    "rcsb_pdb_biological_assembly_cif": {
        "accept": [
            "https://files.rcsb.org/download/6LU7-assembly1.cif.gz",
            "https://files.rcsb.org/download/6lu7-assembly1.cif.gz",
        ],
        "reject": [
            "https://files.rcsb.org/download/6LU7.cif",
            "https://files.rcsb.org/download/6LU7.cif.gz",
            "https://files.rcsb.org/download/6LU7.pdb1.gz",
            "https://files.rcsb.org/download/6LU7-assembly2.cif.gz",
            "https://files.rcsb.org/download/6LU7-sf.cif.gz",
            "https://files.rcsb.org/validation/download/6lu7_validation.cif.gz",
            "https://files.rcsb.org/view/6LU7.cif",
        ],
    },
    "reactome_pathway_sbml_export": {
        "accept": [
            "https://reactome.org/ContentService/exporter/event/R-HSA-70171.sbml",
            "https://www.reactome.org/ContentService/exporter/event/R-HSA-70171.sbml",
        ],
        "reject": [
            "https://reactome.org/ContentService/exporter/event/R-HSA-70171.sbgn",
            "https://reactome.org/ContentService/exporter/document/event/R-HSA-70171.pdf",
            "https://reactome.org/ContentService/exporter/diagram/R-HSA-70171.svg",
            "https://reactome.org/ReactomeRESTfulAPI/RESTfulWS/biopaxExporter/Level2/70171",
            "https://reactome.org/ReactomeRESTfulAPI/RESTfulWS/biopaxExporter/Level3/70171",
            "https://reactome.org/ContentService/exporter/event/R-HSA-70263.sbml",
            "https://reactome.org/ContentService/exporter/event/R-MMU-70171.sbml",
        ],
    },
    "rfam_riboswitch_covariance_model": {
        "accept": [
            "https://rfam.org/family/RF00162/cm",
            "https://rfam.org/family/RF00162/cm/",
            "https://www.rfam.org/family/RF00162/cm",
        ],
        "reject": [
            "https://rfam.org/family/RF00162/alignment/stockholm?gzip=1&download=1",
            "https://rfam.org/family/RF00162/alignment/fasta?download=1",
            "https://rfam.org/family/RF00162/alignment/pfam?download=1",
            "https://ftp.ebi.ac.uk/pub/databases/Rfam/CURRENT/fasta_files/RF00162.fa.gz",
            "https://rfam.org/family/RF00162/tree",
            "https://rfam.org/family/RF00521/cm",
        ],
    },
    "ucsc_hg38_analysis_set_fasta": {
        "accept": [
            "https://hgdownload.soe.ucsc.edu/goldenPath/hg38/bigZips/analysisSet/hg38.analysisSet.fa.gz",
            "https://hgdownload-euro.soe.ucsc.edu/goldenPath/hg38/bigZips/analysisSet/hg38.analysisSet.fa.gz",
        ],
        "reject": [
            "https://hgdownload.soe.ucsc.edu/goldenPath/hg38/bigZips/hg38.fa.gz",
            "https://hgdownload.soe.ucsc.edu/goldenPath/hg38/bigZips/hg38.2bit",
            "https://hgdownload.soe.ucsc.edu/goldenPath/hg38/bigZips/hg38.chrom.sizes",
            "https://hgdownload.soe.ucsc.edu/goldenPath/hg38/bigZips/analysisSet/hg38.analysisSet.2bit",
            "https://hgdownload.soe.ucsc.edu/goldenPath/hg38/bigZips/analysisSet/hg38.analysisSet.chrom.sizes",
            "https://hgdownload.soe.ucsc.edu/goldenPath/hg19/bigZips/hg19.fa.gz",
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
