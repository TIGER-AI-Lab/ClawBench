"""Offline schema, predicate, and live-verification checks for cultural-heritage-and-archives.

Each task's interceptor predicate must accept the requests a correct
completion issues, reject realistic near-miss requests on the same portal
(wrong serializations, work vs. edition endpoints, OAI-PMH verbs or metadata
prefixes, neighboring artwork/manuscript IDs, or HTML viewer pages), validate
against ``test-cases/task.schema.json``, and match the recorded
live-verification fixture hashes.
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[1]
SUITE = ROOT / "test-cases" / "cultural-heritage-and-archives"
SCHEMA_PATH = ROOT / "test-cases" / "task.schema.json"
CAPTURES = (
    Path(__file__).resolve().parent
    / "fixtures"
    / "cultural_heritage_and_archives_live_captures.json"
)

CASES: dict[str, dict[str, list[str]]] = {
    "bodleian_manuscript_iiif_manifest": {
        "accept": [
            "https://iiif.bodleian.ox.ac.uk/iiif/manifest/e32a277e-91e2-4a6d-8ba6-cc4bad230410.json",
        ],
        "reject": [
            "https://digital.bodleian.ox.ac.uk/objects/e32a277e-91e2-4a6d-8ba6-cc4bad230410/",
            "https://iiif.bodleian.ox.ac.uk/iiif/manifest/e32a277e-91e2-4a6d-8ba6-cc4bad230410",
            "https://iiif.bodleian.ox.ac.uk/iiif/manifest/e32a277e-91e2-4a6d-8ba6-cc4bad230411.json",
            "https://iiif.bodleian.ox.ac.uk/iiif/image/e32a277e-91e2-4a6d-8ba6-cc4bad230410/info.json",
            "https://iiif.bodleian.ox.ac.uk/iiif/canvas/e32a277e-91e2-4a6d-8ba6-cc4bad230410.json",
            "https://iiif.bodleian.ox.ac.uk/iiif/annotation/e32a277e-91e2-4a6d-8ba6-cc4bad230410.json",
            "https://iiif.bodleian.ox.ac.uk/iiif/manifest/748a9d50-5a3a-440e-ab9d-567dd68b6abb.json",
        ],
    },
    "cma_copley_portrait_json": {
        "accept": [
            "https://openaccess-api.clevelandart.org/api/artworks/94979",
            "https://openaccess-api.clevelandart.org/api/artworks/94979/",
        ],
        "reject": [
            "https://openaccess-api.clevelandart.org/api/artworks/",
            "https://openaccess-api.clevelandart.org/api/artworks/?q=Copley",
            "https://openaccess-api.clevelandart.org/api/artworks/94978",
            "https://openaccess-api.clevelandart.org/api/artworks/94980",
            "https://openaccess-api.clevelandart.org/api/artworks/949790",
            "https://openaccess-api.clevelandart.org/api/creators/94979",
            "https://www.clevelandart.org/art/1915.534",
        ],
    },
    "ecodices_stgall_plan_iiif_manifest": {
        "accept": [
            "https://www.e-codices.unifr.ch/metadata/iiif/csg-1092/manifest.json",
            "https://e-codices.unifr.ch/metadata/iiif/csg-1092/manifest.json",
        ],
        "reject": [
            "https://www.e-codices.unifr.ch/en/list/one/csg/1092",
            "https://www.e-codices.unifr.ch/metadata/iiif/csg-0051/manifest.json",
            "https://www.e-codices.unifr.ch/metadata/iiif/csg-0359/manifest.json",
            "https://www.e-codices.unifr.ch/metadata/iiif/csg-1092/canvas/csg-1092_r.json",
            "https://www.e-codices.unifr.ch/metadata/iiif/csg-1092/sequence/normal.json",
            "https://www.e-codices.unifr.ch/metadata/tei/csg-1092.xml",
            "https://www.e-codices.unifr.ch/loris/csg/csg-1092/csg-1092_r.jp2/info.json",
        ],
    },
    "getty_aat_paintings_json": {
        "accept": [
            "https://vocab.getty.edu/aat/300033618.json",
        ],
        "reject": [
            "https://vocab.getty.edu/aat/300033618.rdf",
            "https://vocab.getty.edu/aat/300033618.ttl",
            "https://vocab.getty.edu/aat/300033618.nt",
            "https://vocab.getty.edu/page/aat/300033618",
            "https://vocab.getty.edu/aat/300033618",
            "https://vocab.getty.edu/aat/300047090.json",
            "https://vocab.getty.edu/ulan/500010879.json",
        ],
    },
    "gutenberg_pride_prejudice_txt": {
        "accept": [
            "https://www.gutenberg.org/cache/epub/1342/pg1342.txt",
            "https://gutenberg.org/cache/epub/1342/pg1342.txt",
        ],
        "reject": [
            "https://www.gutenberg.org/cache/epub/1342/pg1342.epub",
            "https://www.gutenberg.org/cache/epub/1342/pg1342-images.epub",
            "https://www.gutenberg.org/cache/epub/1342/pg1342.kf8.images",
            "https://www.gutenberg.org/cache/epub/1342/pg1342.rdf",
            "https://www.gutenberg.org/cache/epub/1342/pg1342-images.html",
            "https://www.gutenberg.org/ebooks/1342",
            "https://www.gutenberg.org/cache/epub/84/pg84.txt",
        ],
    },
    "loc_lcsh_art_authority_json": {
        "accept": [
            "https://id.loc.gov/authorities/subjects/sh85007461.json",
        ],
        "reject": [
            "https://id.loc.gov/authorities/subjects/sh85007461.rdf",
            "https://id.loc.gov/authorities/subjects/sh85007461.ttl",
            "https://id.loc.gov/authorities/subjects/sh85007461.nt",
            "https://id.loc.gov/authorities/subjects/sh85007461.madsrdf.xml",
            "https://id.loc.gov/authorities/subjects/sh85007461.skos.rdf",
            "https://id.loc.gov/authorities/subjects/sh85007461.html",
            "https://id.loc.gov/authorities/subjects/sh85007462.json",
        ],
    },
    "louvre_mona_lisa_json": {
        "accept": [
            "https://collections.louvre.fr/ark:/53355/cl010062370.json",
        ],
        "reject": [
            "https://collections.louvre.fr/ark:/53355/cl010062370",
            "https://collections.louvre.fr/en/ark:/53355/cl010062370",
            "https://collections.louvre.fr/iiif/ark:/53355/cl010062370/manifest.json",
            "https://collections.louvre.fr/ark:/53355/cl010277627.json",
            "https://collections.louvre.fr/ark:/53355/cl010252531.json",
            "https://collections.louvre.fr/ark:/53355/cl010062371.json",
            "https://collections.louvre.fr/recherche?q=Joconde",
        ],
    },
    "met_washington_crossing_json": {
        "accept": [
            "https://collectionapi.metmuseum.org/public/collection/v1/objects/11417",
            "https://collectionapi.metmuseum.org/public/collection/v1/objects/11417/",
        ],
        "reject": [
            "https://collectionapi.metmuseum.org/public/collection/v1/objects",
            "https://collectionapi.metmuseum.org/public/collection/v1/search?q=Washington",
            "https://collectionapi.metmuseum.org/public/collection/v1/departments",
            "https://collectionapi.metmuseum.org/public/collection/v1/objects/436535",
            "https://collectionapi.metmuseum.org/public/collection/v1/objects/11418",
            "https://collectionapi.metmuseum.org/public/collection/v1/objects/114170",
            "https://www.metmuseum.org/art/collection/search/11417",
        ],
    },
    "openlibrary_pride_prejudice_work_json": {
        "accept": [
            "https://openlibrary.org/works/OL66554W.json",
            "https://www.openlibrary.org/works/OL66554W.json",
        ],
        "reject": [
            "https://openlibrary.org/works/OL66554W.rdf",
            "https://openlibrary.org/works/OL66554W.yml",
            "https://openlibrary.org/works/OL66554W",
            "https://openlibrary.org/works/OL66554W/editions.json",
            "https://openlibrary.org/books/OL7353617M.json",
            "https://openlibrary.org/authors/OL21594A.json",
            "https://openlibrary.org/works/OL66562W.json",
        ],
    },
    "rijksmuseum_misty_sea_oai_dc_xml": {
        "accept": [
            "https://data.rijksmuseum.nl/oai?verb=GetRecord&metadataPrefix=oai_dc&identifier=https://id.rijksmuseum.nl/200100988",
            "https://data.rijksmuseum.nl/oai?identifier=https://id.rijksmuseum.nl/200100988&verb=GetRecord&metadataPrefix=oai_dc",
            "https://data.rijksmuseum.nl/oai?verb=GetRecord&metadataPrefix=oai_dc&identifier=https%3A%2F%2Fid.rijksmuseum.nl%2F200100988",
            "https://data.rijksmuseum.nl/oai?metadataPrefix=oai_dc&identifier=https%3a%2f%2fid.rijksmuseum.nl%2f200100988&verb=GetRecord",
        ],
        "reject": [
            "https://data.rijksmuseum.nl/oai?verb=GetRecord&metadataPrefix=lido&identifier=https://id.rijksmuseum.nl/200100988",
            "https://data.rijksmuseum.nl/oai?verb=GetRecord&metadataPrefix=edm&identifier=https://id.rijksmuseum.nl/200100988",
            "https://data.rijksmuseum.nl/oai?verb=ListRecords&metadataPrefix=oai_dc",
            "https://data.rijksmuseum.nl/oai?verb=ListIdentifiers&metadataPrefix=oai_dc",
            "https://data.rijksmuseum.nl/oai?verb=Identify",
            "https://data.rijksmuseum.nl/oai?verb=GetRecord&metadataPrefix=oai_dc&identifier=https://id.rijksmuseum.nl/2001",
            "https://data.rijksmuseum.nl/oai?verb=GetRecord&metadataPrefix=oai_dc&identifier=https://id.rijksmuseum.nl/200100988&verb=GetRecord",
        ],
    },
    "vam_tippoos_tiger_json": {
        "accept": [
            "https://api.vam.ac.uk/v2/object/O61949",
            "https://api.vam.ac.uk/v2/object/O61949/",
        ],
        "reject": [
            "https://api.vam.ac.uk/v2/objects/search?q=Tippoo",
            "https://api.vam.ac.uk/v2/object/O61948",
            "https://api.vam.ac.uk/v2/object/O1023",
            "https://api.vam.ac.uk/v2/object/O619490",
            "https://api.vam.ac.uk/v2/museumobject/O61949",
            "https://www.vam.ac.uk/api/json/museumobject/O61949",
            "https://collections.vam.ac.uk/item/O61949/tippoos-tiger-mechanical-organ/",
        ],
    },
    "vatican_codex_vaticanus_iiif_manifest": {
        "accept": [
            "https://digi.vatlib.it/iiif/MSS_Vat.gr.1209/manifest.json",
        ],
        "reject": [
            "https://digi.vatlib.it/view/MSS_Vat.gr.1209",
            "https://digi.vatlib.it/mss/detail/Vat.gr.1209",
            "https://digi.vatlib.it/iiif/MSS_Vat.gr.1209",
            "https://digi.vatlib.it/iiif/MSS_Vat.lat.3225/manifest.json",
            "https://digi.vatlib.it/iiif/MSS_Vat.gr.1208/manifest.json",
            "https://digi.vatlib.it/iiifimage/MSS_Vat.gr.1209/Vat.gr.1209_0001_fa_0001r.jp2/info.json",
            "https://digi.vatlib.it/iiif/MSS_Vat.gr.1209/canvas/p0001",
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
