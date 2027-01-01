"""Offline and live-capture checks for the cybersecurity-intelligence suite.

Each task's interceptor predicate must accept the requests a correct
completion issues, reject realistic near-miss requests on the same portal
(wrong export formats, adjacent CVEs, wrong MITRE views/domains, archive
dates, or HTML viewer pages), validate against ``test-cases/task.schema.json``,
and match the recorded live endpoint captures.
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[1]
SUITE = ROOT / "test-cases" / "cybersecurity-intelligence"
SCHEMA_PATH = ROOT / "test-cases" / "task.schema.json"
CAPTURES = (
    Path(__file__).resolve().parent
    / "fixtures"
    / "cybersecurity_intelligence_live_captures.json"
)

CASES: dict[str, dict[str, list[str]]] = {
    "cisa_kev_catalog_json": {
        "accept": [
            "https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json",
            "https://cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json",
        ],
        "reject": [
            "https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.csv",
            "https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities_schema.json",
            "https://www.cisa.gov/known-exploited-vulnerabilities-catalog",
            "https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json.bak",
        ],
    },
    "cve_program_log4shell_record_json": {
        "accept": [
            "https://cveawg.mitre.org/api/cve/CVE-2021-44228",
            "https://cveawg.mitre.org/api/cve/CVE-2021-44228/",
        ],
        "reject": [
            "https://cveawg.mitre.org/api/cve/CVE-2021-45046",
            "https://cveawg.mitre.org/api/cve/CVE-2021-45105",
            "https://cveawg.mitre.org/api/cve/CVE-2021-44832",
            "https://www.cve.org/CVERecord?id=CVE-2021-44228",
            "https://cveawg.mitre.org/api/cve/CVE-2021-442280",
        ],
    },
    "cyclonedx_bom_1_6_json_schema": {
        "accept": [
            "https://cyclonedx.org/schema/bom-1.6.schema.json",
            "https://www.cyclonedx.org/schema/bom-1.6.schema.json",
        ],
        "reject": [
            "https://cyclonedx.org/schema/bom-1.5.schema.json",
            "https://cyclonedx.org/schema/bom-1.4.schema.json",
            "https://cyclonedx.org/schema/bom-1.6.xsd",
            "https://cyclonedx.org/schema/spdx.schema.json",
            "https://cyclonedx.org/schema/jsf-0.82.schema.json",
        ],
    },
    "debian_security_tracker_json": {
        "accept": [
            "https://security-tracker.debian.org/tracker/data/json",
            "https://security-tracker.debian.org/tracker/data/json/",
        ],
        "reject": [
            "https://security-tracker.debian.org/tracker/CVE-2021-44228",
            "https://security-tracker.debian.org/tracker/source-package/apache-log4j2",
            "https://security-tracker.debian.org/tracker/status/release/stable",
            "https://security-tracker.debian.org/tracker/data/pts/1",
        ],
    },
    "feodotracker_recommended_ipblocklist_json": {
        "accept": [
            "https://feodotracker.abuse.ch/downloads/ipblocklist_recommended.json",
        ],
        "reject": [
            "https://feodotracker.abuse.ch/downloads/ipblocklist_recommended.txt",
            "https://feodotracker.abuse.ch/downloads/ipblocklist.json",
            "https://feodotracker.abuse.ch/downloads/ipblocklist.csv",
            "https://feodotracker.abuse.ch/downloads/ipblocklist_aggressive.txt",
            "https://feodotracker.abuse.ch/blocklist/",
        ],
    },
    "first_epss_archived_scores_csv": {
        "accept": [
            "https://epss.empiricalsecurity.com/epss_scores-2025-01-15.csv.gz",
            "https://epss.cyentia.com/epss_scores-2025-01-15.csv.gz",
        ],
        "reject": [
            "https://epss.empiricalsecurity.com/epss_scores-current.csv.gz",
            "https://epss.empiricalsecurity.com/epss_scores-2025-01-14.csv.gz",
            "https://epss.empiricalsecurity.com/epss_scores-2025-01-16.csv.gz",
            "https://epss.empiricalsecurity.com/epss_scores-2024-01-15.csv.gz",
            "https://epss.empiricalsecurity.com/epss_scores-2025-01-15.csv",
        ],
    },
    "mitre_attack_enterprise_stix": {
        "accept": [
            "https://raw.githubusercontent.com/mitre-attack/attack-stix-data/master/enterprise-attack/enterprise-attack.json",
            "https://raw.githubusercontent.com/mitre-attack/attack-stix-data/main/enterprise-attack/enterprise-attack.json",
        ],
        "reject": [
            "https://raw.githubusercontent.com/mitre-attack/attack-stix-data/master/mobile-attack/mobile-attack.json",
            "https://raw.githubusercontent.com/mitre-attack/attack-stix-data/master/ics-attack/ics-attack.json",
            "https://raw.githubusercontent.com/mitre-attack/attack-stix-data/master/enterprise-attack/enterprise-attack-14.1.json",
            "https://raw.githubusercontent.com/mitre-attack/attack-stix-data/master/index.json",
            "https://github.com/mitre-attack/attack-stix-data/blob/master/enterprise-attack/enterprise-attack.json",
        ],
    },
    "mitre_capec_mechanisms_csv": {
        "accept": [
            "https://capec.mitre.org/data/csv/1000.csv.zip",
        ],
        "reject": [
            "https://capec.mitre.org/data/csv/3000.csv.zip",
            "https://capec.mitre.org/data/xml/capec_latest.xml",
            "https://capec.mitre.org/data/definitions/1000.html",
            "https://capec.mitre.org/data/csv/1000.csv",
        ],
    },
    "mitre_cwe_research_concepts_csv": {
        "accept": [
            "https://cwe.mitre.org/data/csv/1000.csv.zip",
        ],
        "reject": [
            "https://cwe.mitre.org/data/csv/699.csv.zip",
            "https://cwe.mitre.org/data/csv/1194.csv.zip",
            "https://cwe.mitre.org/data/xml/cwec_latest.xml.zip",
            "https://cwe.mitre.org/data/definitions/1000.html",
            "https://cwe.mitre.org/data/csv/1000.csv",
        ],
    },
    "nvd_log4shell_cve_json": {
        "accept": [
            "https://services.nvd.nist.gov/rest/json/cves/2.0?cveId=CVE-2021-44228",
        ],
        "reject": [
            "https://services.nvd.nist.gov/rest/json/cves/2.0?cveId=CVE-2021-45046",
            "https://services.nvd.nist.gov/rest/json/cves/2.0?cveId=CVE-2021-45105",
            "https://services.nvd.nist.gov/rest/json/cpes/2.0?cpeMatchString=cpe:2.3:a:apache:log4j",
            "https://nvd.nist.gov/vuln/detail/CVE-2021-44228",
            "https://services.nvd.nist.gov/rest/json/cves/2.0?cveId=CVE-2021-442280",
        ],
    },
    "osv_log4shell_advisory_json": {
        "accept": [
            "https://api.osv.dev/v1/vulns/GHSA-jfh8-c2jp-5v3q",
            "https://api.osv.dev/v1/vulns/GHSA-jfh8-c2jp-5v3q/",
        ],
        "reject": [
            "https://api.osv.dev/v1/vulns/GHSA-7rjr-3q55-vv33",
            "https://api.osv.dev/v1/vulns/GHSA-p6xc-xr62-6r2g",
            "https://osv.dev/vulnerability/GHSA-jfh8-c2jp-5v3q",
            "https://api.osv.dev/v1/vulns/CVE-2021-44228",
        ],
    },
    "redhat_security_log4shell_json": {
        "accept": [
            "https://access.redhat.com/hydra/rest/securitydata/cve/CVE-2021-44228.json",
        ],
        "reject": [
            "https://access.redhat.com/hydra/rest/securitydata/cve/CVE-2021-44228.xml",
            "https://access.redhat.com/hydra/rest/securitydata/cve/CVE-2021-45046.json",
            "https://access.redhat.com/hydra/rest/securitydata/cvrf/RHSA-2021:5101.json",
            "https://access.redhat.com/security/cve/CVE-2021-44228",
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
