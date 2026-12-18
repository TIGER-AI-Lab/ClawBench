"""Offline and live-capture checks for the healthcare suite.

Each task's interceptor predicate must accept the requests a correct
completion issues, reject realistic near-miss requests on the same portal
(wrong export formats, revisions, trials, drugs, languages, genome builds,
or code systems), validate against ``test-cases/task.schema.json``, and
match the recorded live endpoint captures.
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[1]
SUITE = ROOT / "test-cases" / "healthcare"
SCHEMA_PATH = ROOT / "test-cases" / "task.schema.json"
CAPTURES = (
    Path(__file__).resolve().parent / "fixtures" / "healthcare_live_captures.json"
)

CASES: dict[str, dict[str, list[str]]] = {
    "clinicaltrials_pfizer_covid_study_json": {
        "accept": [
            "https://clinicaltrials.gov/api/v2/studies/NCT04368728?format=json",
            "https://www.clinicaltrials.gov/api/v2/studies/NCT04368728?format=json",
            "https://clinicaltrials.gov/api/v2/studies/NCT04368728?markupFormat=markdown&format=json",
        ],
        "reject": [
            "https://clinicaltrials.gov/api/v2/studies/NCT04368728?format=csv",
            "https://clinicaltrials.gov/api/v2/studies/NCT04368728?format=fhir.json",
            "https://clinicaltrials.gov/api/v2/studies/NCT04368728",
            "https://clinicaltrials.gov/study/NCT04368728",
            "https://clinicaltrials.gov/api/v2/studies/NCT04470427?format=json",
            "https://clinicaltrials.gov/api/v2/studies?query.term=NCT04368728&format=json",
        ],
    },
    "clinvar_grch38_variants_vcf_gz": {
        "accept": [
            "https://ftp.ncbi.nlm.nih.gov/pub/clinvar/vcf_GRCh38/clinvar.vcf.gz",
        ],
        "reject": [
            "https://ftp.ncbi.nlm.nih.gov/pub/clinvar/vcf_GRCh37/clinvar.vcf.gz",
            "https://ftp.ncbi.nlm.nih.gov/pub/clinvar/vcf_GRCh38/clinvar.vcf.gz.md5",
            "https://ftp.ncbi.nlm.nih.gov/pub/clinvar/vcf_GRCh38/clinvar.vcf.gz.tbi",
            "https://ftp.ncbi.nlm.nih.gov/pub/clinvar/vcf_GRCh38/clinvar_papu.vcf.gz",
            "https://ftp.ncbi.nlm.nih.gov/pub/clinvar/vcf_GRCh38/archive_2.0/2026/clinvar_20261201.vcf.gz",
            "https://ftp.ncbi.nlm.nih.gov/pub/clinvar/tab_delimited/variant_summary.txt.gz",
        ],
    },
    "dailymed_ozempic_prescribing_pdf": {
        "accept": [
            "https://dailymed.nlm.nih.gov/dailymed/getFile.cfm?setid=27f15fac-7d98-4114-a2ec-92494a91da98&type=pdf",
            "https://dailymed.nlm.nih.gov/dailymed/getFile.cfm?type=pdf&setid=27f15fac-7d98-4114-a2ec-92494a91da98",
        ],
        "reject": [
            "https://dailymed.nlm.nih.gov/dailymed/getFile.cfm?setid=27f15fac-7d98-4114-a2ec-92494a91da98&type=zip",
            "https://dailymed.nlm.nih.gov/dailymed/services/v2/spls/27f15fac-7d98-4114-a2ec-92494a91da98.xml",
            "https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=27f15fac-7d98-4114-a2ec-92494a91da98",
            "https://dailymed.nlm.nih.gov/dailymed/getFile.cfm?setid=00000000-0000-0000-0000-000000000000&type=pdf",
            "https://dailymed.nlm.nih.gov/dailymed/getFile.cfm?setid=27f15fac-7d98-4114-a2ec-92494a91da98",
            "https://dailymed.nlm.nih.gov/dailymed/getFile.cfm?setid=27f15fac-7d98-4114-a2ec-92494a91da98&type=pdf&type=zip",
        ],
    },
    "drugsatfda_ozempic_2023_label_pdf": {
        "accept": [
            "https://www.accessdata.fda.gov/drugsatfda_docs/label/2023/209637s020s021lbl.pdf",
            "http://www.accessdata.fda.gov/drugsatfda_docs/label/2023/209637s020s021lbl.pdf",
            "https://accessdata.fda.gov/drugsatfda_docs/label/2023/209637s020s021lbl.pdf",
        ],
        "reject": [
            "https://www.accessdata.fda.gov/drugsatfda_docs/appletter/2023/209637s020s021ltr.pdf",
            "https://www.accessdata.fda.gov/drugsatfda_docs/label/2017/209637lbl.pdf",
            "https://www.accessdata.fda.gov/drugsatfda_docs/label/2022/209637s009lbl.pdf",
            "https://www.accessdata.fda.gov/drugsatfda_docs/label/2025/209637s025lbl.pdf",
            "https://www.accessdata.fda.gov/scripts/cder/daf/index.cfm?event=overview.process&ApplNo=209637",
            "https://www.accessdata.fda.gov/drugsatfda_docs/label/2023/213051s012lbl.pdf",
        ],
    },
    "ema_human_veterinary_medicines_xlsx": {
        "accept": [
            "https://www.ema.europa.eu/en/documents/report/medicines-output-medicines-report_en.xlsx",
            "https://ema.europa.eu/en/documents/report/medicines-output-medicines-report_en.xlsx",
        ],
        "reject": [
            "https://www.ema.europa.eu/en/documents/report/medicines-output-orphan_designations-report_en.xlsx",
            "https://www.ema.europa.eu/en/documents/report/medicines-output-post_authorisation_report_en.xlsx",
            "https://www.ema.europa.eu/en/documents/report/medicines-output-herbal_medicines-report_en.xlsx",
            "https://www.ema.europa.eu/en/documents/report/medicines-output-medicines-report_en.pdf",
            "https://www.ema.europa.eu/en/medicines/download-medicine-data",
        ],
    },
    "fda_ndc_directory_text_zip": {
        "accept": [
            "https://www.accessdata.fda.gov/cder/ndctext.zip",
            "https://accessdata.fda.gov/cder/ndctext.zip",
        ],
        "reject": [
            "https://www.accessdata.fda.gov/cder/ndcxls.zip",
            "https://www.accessdata.fda.gov/cder/ndc_unfinished_text.zip",
            "https://www.accessdata.fda.gov/cder/ndctext.txt",
            "https://www.accessdata.fda.gov/scripts/cder/ndc/index.cfm",
            "https://www.fda.gov/drugs/drug-approvals-and-databases/national-drug-code-directory",
        ],
    },
    "fda_orange_book_current_zip": {
        "accept": [
            "https://www.fda.gov/media/76860/download",
            "https://fda.gov/media/76860/download",
            "https://www.fda.gov/media/76860/download?attachment",
        ],
        "reject": [
            "https://www.fda.gov/media/72973/download",
            "https://www.fda.gov/media/71474/download",
            "https://www.fda.gov/media/76860/download/extra",
            "https://www.fda.gov/drugs/drug-approvals-and-databases/orange-book-data-files",
            "https://www.accessdata.fda.gov/scripts/cder/ob/index.cfm",
        ],
    },
    "medlineplus_connect_e119_json": {
        "accept": [
            "https://connect.medlineplus.gov/service?mainSearchCriteria.v.cs=2.16.840.1.113883.6.90&mainSearchCriteria.v.c=E11.9&knowledgeResponseType=application/json",
            "https://connect.medlineplus.gov/service?knowledgeResponseType=application%2Fjson&mainSearchCriteria.v.c=E11.9&mainSearchCriteria.v.cs=2.16.840.1.113883.6.90",
        ],
        "reject": [
            "https://connect.medlineplus.gov/service?mainSearchCriteria.v.cs=2.16.840.1.113883.6.90&mainSearchCriteria.v.c=E11.9",
            "https://connect.medlineplus.gov/service?mainSearchCriteria.v.cs=2.16.840.1.113883.6.90&mainSearchCriteria.v.c=E11.9&knowledgeResponseType=application/xml",
            "https://connect.medlineplus.gov/service?mainSearchCriteria.v.cs=2.16.840.1.113883.6.103&mainSearchCriteria.v.c=E11.9&knowledgeResponseType=application/json",
            "https://connect.medlineplus.gov/service?mainSearchCriteria.v.cs=2.16.840.1.113883.6.96&mainSearchCriteria.v.c=44054006&knowledgeResponseType=application/json",
            "https://connect.medlineplus.gov/service?mainSearchCriteria.v.cs=2.16.840.1.113883.6.90&mainSearchCriteria.v.c=E10.9&knowledgeResponseType=application/json",
            "https://connect.medlineplus.gov/service?mainSearchCriteria.v.cs=2.16.840.1.113883.6.90&mainSearchCriteria.v.c=I10&knowledgeResponseType=application/json",
        ],
    },
    "nice_ng28_type2_diabetes_guideline_pdf": {
        "accept": [
            "https://www.nice.org.uk/guidance/ng28/resources/type-2-diabetes-in-adults-management-pdf-1837338615493",
            "https://nice.org.uk/guidance/ng28/resources/type-2-diabetes-in-adults-management-pdf-1837338615493",
        ],
        "reject": [
            "https://www.nice.org.uk/guidance/ng28",
            "https://www.nice.org.uk/guidance/ng28/chapter/Recommendations",
            "https://www.nice.org.uk/guidance/ng28/resources/visual-summary-full-version-choosing-medicines-for-firstline-and-further-treatment-pdf-10956472093",
            "https://www.nice.org.uk/guidance/ng17/resources/type-1-diabetes-in-adults-diagnosis-and-management-pdf-1837276469701",
            "https://www.nice.org.uk/guidance/ng28/resources/type-2-diabetes-in-adults-management-pdf-18373386154930",
        ],
    },
    "nppes_npi_provider_record_json": {
        "accept": [
            "https://npiregistry.cms.hhs.gov/api/?version=2.1&number=1003000126",
            "https://npiregistry.cms.hhs.gov/api/?number=1003000126&version=2.1",
            "https://npiregistry.cms.hhs.gov/api?version=2.1&number=1003000126",
        ],
        "reject": [
            "https://npiregistry.cms.hhs.gov/api/?version=2.0&number=1003000126",
            "https://npiregistry.cms.hhs.gov/api/?version=2.1&number=1003000127",
            "https://npiregistry.cms.hhs.gov/api/?version=2.1&first_name=JOHN&state=CA",
            "https://npiregistry.cms.hhs.gov/api/?number=1003000126",
            "https://npiregistry.cms.hhs.gov/search",
            "https://npiregistry.cms.hhs.gov/provider-view/1003000126",
        ],
    },
    "orphadata_rare_diseases_en_xml": {
        "accept": [
            "https://www.orphadata.com/data/xml/en_product1.xml",
            "https://orphadata.com/data/xml/en_product1.xml",
        ],
        "reject": [
            "https://www.orphadata.com/data/xml/fr_product1.xml",
            "https://www.orphadata.com/data/xml/de_product1.xml",
            "https://www.orphadata.com/data/xml/en_product4.xml",
            "https://www.orphadata.com/data/xml/en_product6.xml",
            "https://www.orphadata.com/data/xml/en_product9_prev.xml",
            "https://www.orphadata.com/diseases/",
        ],
    },
    "pubmed_efetch_pmid33301246_xml": {
        "accept": [
            "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?db=pubmed&id=33301246&retmode=xml",
            "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?retmode=xml&id=33301246&db=pubmed",
        ],
        "reject": [
            "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?db=pmc&id=33301246&retmode=xml",
            "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?db=pubmed&id=33301246&retmode=text",
            "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?db=pubmed&id=33301246&retmode=json",
            "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi?db=pubmed&id=33301246&retmode=xml",
            "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?db=pubmed&id=33378609&retmode=xml",
            "https://pubmed.ncbi.nlm.nih.gov/33301246/",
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
