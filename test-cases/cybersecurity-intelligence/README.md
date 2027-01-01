# Cybersecurity Intelligence (Isolated Category Proposal)

Twelve public-portal request-initiation workflows covering vulnerability catalogs, threat-intelligence feeds, weakness/attack-pattern taxonomies, and SBOM schemas where adjacent formats, archive dates, or follow-up CVE records sit beside the requested export.

Released `test-cases/v1/` and `test-cases/v2/` corpora and framework code are untouched.

| Task | Portal | Target | Key near-misses excluded |
| --- | --- | --- | --- |
| `cisa_kev_catalog_json` | CISA KEV Catalog | KEV catalog JSON feed (`known_exploited_vulnerabilities.json`) | CSV feed (`known_exploited_vulnerabilities.csv`), JSON schema (`known_exploited_vulnerabilities_schema.json`), HTML catalog page |
| `cve_program_log4shell_record_json` | CVE Program | Official CVE JSON 5.x record for `CVE-2021-44228` | `CVE-2021-45046`, `CVE-2021-45105`, `CVE-2021-44832`, HTML `cve.org/CVERecord` page |
| `cyclonedx_bom_1_6_json_schema` | OWASP CycloneDX | CycloneDX v1.6 BOM JSON Schema (`bom-1.6.schema.json`) | `bom-1.5.schema.json`, `bom-1.4.schema.json`, XML XSD (`bom-1.6.xsd`), `spdx.schema.json`, `jsf-0.82.schema.json` |
| `debian_security_tracker_json` | Debian Security Tracker | Full Debian Security Tracker JSON feed (`/tracker/data/json`) | Individual CVE HTML pages, source-package pages, release status pages, PTS feeds |
| `feodotracker_recommended_ipblocklist_json` | abuse.ch Feodo Tracker | Recommended C2 IP blocklist JSON (`ipblocklist_recommended.json`) | `ipblocklist_recommended.txt`, `ipblocklist.json`, `ipblocklist.csv`, HTML blocklist page |
| `first_epss_archived_scores_csv` | FIRST EPSS | Archived 2025-01-15 EPSS CSV snapshot (`epss_scores-2025-01-15.csv.gz`) | Rolling current snapshot (`epss_scores-current.csv.gz`), adjacent dates (`2025-01-14`, `2025-01-16`) |
| `mitre_attack_enterprise_stix` | MITRE ATT&CK STIX | Enterprise ATT&CK STIX 2.1 bundle (`enterprise-attack.json`) | `mobile-attack.json`, `ics-attack.json`, versioned archive files, `index.json`, GitHub HTML blob page |
| `mitre_capec_mechanisms_csv` | MITRE CAPEC | Mechanisms of Attack View-1000 CSV archive (`1000.csv.zip`) | Domains of Attack (`3000.csv.zip`), XML (`capec_latest.xml`), HTML view page |
| `mitre_cwe_research_concepts_csv` | MITRE CWE | Research Concepts View-1000 CSV archive (`1000.csv.zip`) | Software Development (`699.csv.zip`), Hardware Design (`1194.csv.zip`), XML (`cwec_latest.xml.zip`), HTML view page |
| `nvd_log4shell_cve_json` | NIST NVD | NVD API 2.0 JSON for `CVE-2021-44228` | `CVE-2021-45046`, `CVE-2021-45105`, CPE API (`/cpes/2.0`), HTML detail page |
| `osv_log4shell_advisory_json` | OSV.dev | Log4Shell advisory JSON (`v1/vulns/GHSA-jfh8-c2jp-5v3q`) | Follow-up Log4j advisories (`GHSA-7rjr-3q55-vv33`, `GHSA-p6xc-xr62-6r2g`), HTML web page |
| `redhat_security_log4shell_json` | Red Hat Security Data | Red Hat Security Data JSON for `CVE-2021-44228` | XML export (`CVE-2021-44228.xml`), `CVE-2021-45046.json`, CVRF files, HTML CVE page |

## Validation

- **Offline suite (`tests/test_cybersecurity_intelligence_suite.py`):** validates every `task.json` against `test-cases/task.schema.json`, checks regex acceptance of target URLs, verifies rejection of realistic near-misses and wrong HTTP methods, and checks SHA-256 integrity against `tests/fixtures/cybersecurity_intelligence_live_captures.json`.
- **Live endpoint verification:** every target URL was requested twice over HTTPS (`GET`, HTTP 200) directly against the live public portal with no login, payment credentials, or CAPTCHA gate.
- **Not covered here:** full Chrome CDP UI click-through recordings, paid-model agent rollouts, Stage-2 LLM judging, and human timing studies.

## Running

```bash
uv run clawbench-run test-cases/cybersecurity-intelligence/cisa_kev_catalog_json --human
```
