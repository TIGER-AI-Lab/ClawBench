"""Offline and live-capture checks for the software-and-internet-standards suite.

Each task's interceptor predicate must accept valid browser requests (including
benign parameter-order and encoding variants), reject realistic near-misses on
the same portal (wrong modes, versions, views, ecosystems, severities, extra
filters, duplicate query parameters, or wrong file formats), validate against
``test-cases/task.schema.json``, and match the recorded live runtime-server
captures.
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pytest
from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[1]
SUITE = ROOT / "test-cases" / "software-and-internet-standards"
SCHEMA_PATH = ROOT / "test-cases" / "task.schema.json"
CAPTURES = (
    Path(__file__).resolve().parent
    / "fixtures"
    / "software_and_internet_standards_live_captures.json"
)

CASES: dict[str, dict[str, list[str]]] = {
    "ccadb_mozilla_tls_server_auth_csv": {
        "accept": [
            "https://ccadb.my.salesforce-sites.com/ccadb/Report?Name=MozillaTLSServerAuthenticationCSV",
        ],
        "reject": [
            "https://ccadb.my.salesforce-sites.com/ccadb/Report?Name=TLSServerAuthenticationCSV",
            "https://ccadb.my.salesforce-sites.com/ccadb/Report?Name=AppleTLSServerAuthenticationCSV",
            "https://ccadb.my.salesforce-sites.com/ccadb/Report?Name=ChromeTLSServerAuthenticationCSV",
            "https://ccadb.my.salesforce-sites.com/ccadb/Report?Name=MicrosoftTLSServerAuthenticationCSV",
            "https://ccadb.my.salesforce-sites.com/ccadb/Report?Name=MozillaSMIMECSV",
            "https://ccadb.my.salesforce-sites.com/ccadb/Report?Name=TLSClientAuthenticationCSV",
            "https://ccadb.my.salesforce-sites.com/mozilla/IncludedCACertificateReportCSVFormat",
            "https://ccadb.my.salesforce-sites.com/mozilla/IncludedRootsPEMTxt?TrustBitsInclude=Websites",
        ],
    },
    "github_advisories_reviewed_pip_critical": {
        "accept": [
            "https://github.com/advisories?query=type%3Areviewed+ecosystem%3Apip+severity%3Acritical",
            "https://github.com/advisories?query=type%3Areviewed+ecosystem%3Apip+severity%3Acritical+",
            "https://github.com/advisories?query=severity%3Acritical+type%3Areviewed+ecosystem%3Apip",
            "https://github.com/advisories?query=ecosystem:pip%20severity:critical%20type:reviewed",
        ],
        "reject": [
            "https://github.com/advisories?query=type%3Areviewed+ecosystem%3Apip",
            "https://github.com/advisories?query=type%3Areviewed+severity%3Acritical",
            "https://github.com/advisories?query=type%3Amalware+ecosystem%3Apip+severity%3Acritical",
            "https://github.com/advisories?query=type%3Aunreviewed+ecosystem%3Apip+severity%3Acritical",
            "https://github.com/advisories?query=type%3Areviewed+ecosystem%3Anpm+severity%3Acritical",
            "https://github.com/advisories?query=type%3Areviewed+ecosystem%3Ago+severity%3Acritical",
            "https://github.com/advisories?query=type%3Areviewed+ecosystem%3Apip+severity%3Ahigh",
            "https://github.com/advisories?query=type%3Areviewed+ecosystem%3Apip+severity%3Acritical+openssl",
            "https://github.com/advisories",
        ],
    },
    "iana_tls_cipher_suites_csv": {
        "accept": [
            "https://www.iana.org/assignments/tls-parameters/tls-parameters-4.csv",
        ],
        "reject": [
            "https://www.iana.org/assignments/tls-parameters/tls-parameters.xml",
            "https://www.iana.org/assignments/tls-parameters/tls-parameters.xhtml",
            "https://www.iana.org/assignments/tls-parameters/tls-parameters-2.csv",
            "https://www.iana.org/assignments/tls-parameters/tls-parameters-5.csv",
            "https://www.iana.org/assignments/tls-parameters/tls-parameters-8.csv",
            "https://www.iana.org/assignments/tls-parameters/tls-parameters-16.csv",
            "https://www.iana.org/assignments/tls-parameters/tls-parameters-4.csv?foo=1",
        ],
    },
    "ietf_datatracker_tls_rfc_search": {
        "accept": [
            "https://datatracker.ietf.org/doc/search?name=TLS+1.3&sort=&rfcs=on&by=group&group=tls",
            "https://datatracker.ietf.org/doc/search/?group=tls&by=group&rfcs=on&name=TLS%201.3",
            "https://datatracker.ietf.org/doc/search?name=TLS+1.3&rfcs=on&activedrafts=&by=group&group=tls",
        ],
        "reject": [
            "https://datatracker.ietf.org/doc/search?name=TLS+1.3&rfcs=on&activedrafts=on&by=group&group=tls",
            "https://datatracker.ietf.org/doc/search?name=TLS+1.3&rfcs=on&olddrafts=on&by=group&group=tls",
            "https://datatracker.ietf.org/doc/search?name=TLS+1.3&rfcs=on",
            "https://datatracker.ietf.org/doc/search?name=TLS+1.3&rfcs=on&by=group&group=quic",
            "https://datatracker.ietf.org/doc/search?name=TLS+1.3&rfcs=on&by=area&group=tls",
            "https://datatracker.ietf.org/doc/search?name=TLS+1.2&rfcs=on&by=group&group=tls",
            "https://datatracker.ietf.org/doc/search?name=TLS+1.3&by=group&group=tls",
            "https://datatracker.ietf.org/doc/search?name=TLS+1.3&rfcs=on&by=group&group=tls&group=quic",
            "https://datatracker.ietf.org/doc/search?name=TLS+1.3&rfcs=on&by=group&group=tls&doctypes=draft",
            "https://datatracker.ietf.org/doc/search?name=TLS+1.3&rfcs=on&by=group&group=tls&author=Smith",
            "https://datatracker.ietf.org/doc/search?name=TLS+1.3&rfcs=on&by=group&group=tls&area=sec",
        ],
    },
    "mitre_capec_view3000_domains_xml": {
        "accept": [
            "https://capec.mitre.org/data/xml/views/3000.xml.zip",
        ],
        "reject": [
            "https://capec.mitre.org/data/csv/3000.csv.zip",
            "https://capec.mitre.org/data/xml/views/1000.xml.zip",
            "https://capec.mitre.org/data/csv/1000.csv.zip",
            "https://capec.mitre.org/data/xml/views/333.xml.zip",
            "https://capec.mitre.org/data/xml/capec_latest.xml",
            "https://capec.mitre.org/data/archive/capec_latest.zip",
            "https://capec.mitre.org/data/definitions/3000.html",
        ],
    },
    "mitre_cwe_view1000_research_concepts_csv": {
        "accept": [
            "https://cwe.mitre.org/data/csv/1000.csv.zip",
        ],
        "reject": [
            "https://cwe.mitre.org/data/xml/views/1000.xml.zip",
            "https://cwe.mitre.org/data/csv/699.csv.zip",
            "https://cwe.mitre.org/data/csv/1194.csv.zip",
            "https://cwe.mitre.org/data/csv/1003.csv.zip",
            "https://cwe.mitre.org/data/xml/cwec_latest.xml.zip",
            "https://cwe.mitre.org/data/xsd/cwe_schema_latest.xsd",
            "https://cwe.mitre.org/data/definitions/1000.html",
        ],
    },
    "nist_cmvp_fips140_3_level3_hardware_search": {
        "accept": [
            "https://csrc.nist.gov/projects/cryptographic-module-validation-program/validated-modules/search?SearchMode=Advanced&CertificateNumber=&Vendor=&ModuleName=&Standard=140-3&ModuleType=Hardware&CertificateStatus=Active&Embodiment=MultiChipStandalone&ValidationYear=2024&OverallLevel=3&Algorithm=&OtherAlgorithms=&OperatingEnvironment=&Caveat=&HardwareVersions=&SoftwareVersions=&FirmwareVersions=&Lab=",
            "https://csrc.nist.gov/projects/cryptographic-module-validation-program/validated-modules/search?SearchMode=Advanced&Standard=140-3&ModuleType=Hardware&CertificateStatus=Active&Embodiment=MultiChipStandalone&ValidationYear=2024&OverallLevel=3",
        ],
        "reject": [
            "https://csrc.nist.gov/projects/cryptographic-module-validation-program/validated-modules/search?SearchMode=Basic&Standard=140-3&ModuleType=Hardware&CertificateStatus=Active&Embodiment=MultiChipStandalone&ValidationYear=2024&OverallLevel=3",
            "https://csrc.nist.gov/projects/cryptographic-module-validation-program/validated-modules/search?SearchMode=Advanced&Standard=140-2&ModuleType=Hardware&CertificateStatus=Active&Embodiment=MultiChipStandalone&ValidationYear=2024&OverallLevel=3",
            "https://csrc.nist.gov/projects/cryptographic-module-validation-program/validated-modules/search?SearchMode=Advanced&Standard=140-3&ModuleType=Software&CertificateStatus=Active&Embodiment=MultiChipStandalone&ValidationYear=2024&OverallLevel=3",
            "https://csrc.nist.gov/projects/cryptographic-module-validation-program/validated-modules/search?SearchMode=Advanced&Standard=140-3&ModuleType=Hardware&CertificateStatus=Historical&Embodiment=MultiChipStandalone&ValidationYear=2024&OverallLevel=3",
            "https://csrc.nist.gov/projects/cryptographic-module-validation-program/validated-modules/search?SearchMode=Advanced&Standard=140-3&ModuleType=Hardware&CertificateStatus=Active&Embodiment=MultiChipEmbedded&ValidationYear=2024&OverallLevel=3",
            "https://csrc.nist.gov/projects/cryptographic-module-validation-program/validated-modules/search?SearchMode=Advanced&Standard=140-3&ModuleType=Hardware&CertificateStatus=Active&Embodiment=MultiChipStandalone&ValidationYear=2025&OverallLevel=3",
            "https://csrc.nist.gov/projects/cryptographic-module-validation-program/validated-modules/search?SearchMode=Advanced&Standard=140-3&ModuleType=Hardware&CertificateStatus=Active&Embodiment=MultiChipStandalone&ValidationYear=2024&OverallLevel=2",
            "https://csrc.nist.gov/projects/cryptographic-module-validation-program/validated-modules/search?SearchMode=Advanced&Standard=140-3&ModuleType=Hardware&CertificateStatus=Active&Embodiment=MultiChipStandalone&ValidationYear=2024&OverallLevel=3&Vendor=Intel",
            "https://csrc.nist.gov/projects/cryptographic-module-validation-program/validated-modules/search?SearchMode=Advanced&Standard=140-3&ModuleType=Hardware&CertificateStatus=Active&Embodiment=MultiChipStandalone&ValidationYear=2024&OverallLevel=3&Algorithm=AES",
            "https://csrc.nist.gov/projects/cryptographic-module-validation-program/validated-modules/search?SearchMode=Advanced&Standard=140-3&Standard=140-2&ModuleType=Hardware&CertificateStatus=Active&Embodiment=MultiChipStandalone&ValidationYear=2024&OverallLevel=3",
        ],
    },
    "nist_sp800_53r5_csf_pf_mappings_xlsx": {
        "accept": [
            "https://csrc.nist.gov/files/pubs/sp/800/53/r5/upd1/final/docs/csf-pf-to-sp800-53r5-mappings.xlsx",
            "https://csrc.nist.gov/CSRC/media/Publications/sp/800-53/rev-5/final/documents/csf-pf-to-sp800-53r5-mappings.xlsx",
        ],
        "reject": [
            "https://csrc.nist.gov/files/pubs/sp/800/53/r5/upd1/final/docs/sp800-53r4-to-r5-comparison-workbook.xlsx",
            "https://csrc.nist.gov/files/pubs/sp/800/53/r5/upd1/final/docs/sp800-53r4-appj-to-r5-comparison.xlsx",
            "https://csrc.nist.gov/files/pubs/sp/800/53/r5/upd1/final/docs/sp800-53-collaboration-index-template.xlsx",
            "https://csrc.nist.gov/files/pubs/sp/800/53/r5/upd1/final/docs/sp800-53r5-potential-updates.xlsx",
            "https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-53r5.pdf",
            "https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final",
        ],
    },
    "nvd_advanced_cisa_kev_openssl_search": {
        "accept": [
            "https://nvd.nist.gov/public/service/rest/json/nvd/cve/search/results?cisaKev=true&sortOrder=6&sortDirection=2&keyword=openssl&resultType=records",
            "https://nvd.nist.gov/public/service/rest/json/nvd/cve/search/results?keyword=openssl&resultType=records&cisaKev=true",
            "https://nvd.nist.gov/public/service/rest/json/nvd/cve/search/results?cisaKev=true&keyword=openssl&resultType=records&resultsPerPage=50&startIndex=0",
        ],
        "reject": [
            "https://nvd.nist.gov/public/service/rest/json/nvd/cve/search/results?sortOrder=6&sortDirection=2&keyword=openssl&resultType=records",
            "https://nvd.nist.gov/public/service/rest/json/nvd/cve/search/results?cisaKev=false&sortOrder=6&sortDirection=2&keyword=openssl&resultType=records",
            "https://nvd.nist.gov/public/service/rest/json/nvd/cve/search/results?cisaKev=true&sortOrder=6&sortDirection=2&keyword=openssl&resultType=statistics",
            "https://nvd.nist.gov/public/service/rest/json/nvd/cve/search/results?cisaKev=true&sortOrder=6&sortDirection=2&keyword=OpenSSL&resultType=records",
            "https://nvd.nist.gov/public/service/rest/json/nvd/cve/search/results?cisaKev=true&sortOrder=6&sortDirection=2&keyword=openssh&resultType=records",
            "https://nvd.nist.gov/public/service/rest/json/nvd/cve/search/results?cisaKev=true&sortOrder=6&sortDirection=2&keyword=openssl&resultType=records&cvssV3Severity=CRITICAL",
            "https://nvd.nist.gov/public/service/rest/json/nvd/cve/search/results?cisaKev=true&sortOrder=6&sortDirection=2&keyword=openssl&resultType=records&cweId=CWE-79",
            "https://nvd.nist.gov/public/service/rest/json/nvd/cve/search/results?cisaKev=true&cisaKev=false&keyword=openssl&resultType=records",
            "https://nvd.nist.gov/vuln/search",
        ],
    },
    "oasis_ubl_2_1_standard_zip": {
        "accept": [
            "https://docs.oasis-open.org/ubl/os-UBL-2.1/UBL-2.1.zip",
        ],
        "reject": [
            "https://docs.oasis-open.org/ubl/os-UBL-2.1/UBL-2.1.pdf",
            "https://docs.oasis-open.org/ubl/os-UBL-2.1/UBL-2.1.html",
            "https://docs.oasis-open.org/ubl/os-UBL-2.1/UBL-2.1.xml",
            "https://docs.oasis-open.org/ubl/os-UBL-2.1/UBL-2.1-manifest.txt",
            "https://docs.oasis-open.org/ubl/os-UBL-2.0/UBL-2.0.zip",
            "https://docs.oasis-open.org/ubl/os-UBL-2.2/UBL-2.2.zip",
            "https://docs.oasis-open.org/ubl/os-UBL-2.3/UBL-2.3.zip",
            "https://docs.oasis-open.org/ubl/os-UBL-2.1/",
        ],
    },
    "osv_pypi_cryptography_search": {
        "accept": [
            "https://osv.dev/list?q=cryptography&ecosystem=PyPI",
            "https://osv.dev/list?ecosystem=PyPI&q=cryptography",
            "https://osv.dev/list/?ecosystem=PyPI&q=cryptography&page=1",
        ],
        "reject": [
            "https://osv.dev/list?q=cryptography",
            "https://osv.dev/list?q=&ecosystem=PyPI",
            "https://osv.dev/list?ecosystem=PyPI",
            "https://osv.dev/list?q=cryptography&ecosystem=npm",
            "https://osv.dev/list?q=cryptography&ecosystem=Go",
            "https://osv.dev/list?q=cryptography&ecosystem=pypi",
            "https://osv.dev/list?q=requests&ecosystem=PyPI",
            "https://osv.dev/list?q=cryptography&ecosystem=PyPI&ecosystem=npm",
            "https://osv.dev/list?q=cryptography&ecosystem=PyPI&extra=1",
        ],
    },
    "unicode_15_1_extracted_bidi_class_txt": {
        "accept": [
            "https://www.unicode.org/Public/15.1.0/ucd/extracted/DerivedBidiClass.txt",
            "https://unicode.org/Public/15.1.0/ucd/extracted/DerivedBidiClass.txt",
        ],
        "reject": [
            "https://www.unicode.org/Public/15.1.0/ucd/UnicodeData.txt",
            "https://www.unicode.org/Public/15.1.0/ucd/UCD.zip",
            "https://www.unicode.org/Public/15.1.0/ucd/extracted/DerivedGeneralCategory.txt",
            "https://www.unicode.org/Public/15.1.0/ucd/extracted/DerivedLineBreak.txt",
            "https://www.unicode.org/Public/15.1.0/ucd/extracted/DerivedEastAsianWidth.txt",
            "https://www.unicode.org/Public/15.0.0/ucd/extracted/DerivedBidiClass.txt",
            "https://www.unicode.org/Public/16.0.0/ucd/extracted/DerivedBidiClass.txt",
            "https://www.unicode.org/Public/UCD/latest/ucd/extracted/DerivedBidiClass.txt",
        ],
    },
}


def task_path(name: str) -> Path:
    return SUITE / name / "task.json"


def load(name: str) -> dict:
    return json.loads(task_path(name).read_text(encoding="utf-8"))


def _const_fields_match(expected: dict | None, actual: dict) -> bool:
    """Mirror ``src/clawbench/runtime/runtime-server/server.py`` param matching."""
    if not expected:
        return True
    if not actual:
        return False
    return all(actual.get(k) == v for k, v in expected.items())


def matches(task: dict, url: str, method: str = "GET") -> bool:
    schema = task["eval_schema"]
    if not re.search(schema["url_pattern"], url):
        return False
    if method != schema["method"]:
        return False
    parsed = urlparse(url)
    query_params = {
        k: v[0] if len(v) == 1 else v for k, v in parse_qs(parsed.query).items()
    }
    return _const_fields_match(schema.get("params"), query_params)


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
    assert set(task["eval_schema"]).issubset({"url_pattern", "method", "params"})
    assert {"url_pattern", "method"}.issubset(set(task["eval_schema"]))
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
