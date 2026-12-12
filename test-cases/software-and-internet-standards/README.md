# Software and internet standards workflows

This proposed category contains 12 public-portal browser workflows spanning cryptographic module validation, vulnerability databases, internet protocol standardization, PKI root-store governance, security control mappings, weakness and attack-pattern taxonomies, electronic-business schemas, and character-encoding archives. Released V1/V2 corpora and framework code are unchanged.

Five of the twelve workflows exercise multi-control interactive search and filtering forms guarded by `eval_schema.params` and strict URL patterns, while the remaining seven require navigating dense standards portals where 5–20 near-identical views, versions, or formats sit beside the target download.

| Workflow | Mode | Target artifact / query | Key near-misses excluded |
|---|---|---|---|
| `nist_cmvp_fips140_3_level3_hardware_search` | Multi-control query (`params`) | NIST CMVP Advanced search: Active FIPS 140-3 Hardware, Multi-chip standalone, Overall Level 3, Validation Year 2024 | Basic mode, FIPS 140-2, Software/Firmware, Historical/Revoked, other levels/years, unwanted extra filters |
| `nvd_advanced_cisa_kev_openssl_search` | Multi-control query (`params`) | NIST NVD Advanced search: lowercase `openssl`, CISA KEV = Yes, Vulnerability Records | Unfiltered search, `cisaKev=false`, Statistics result type, unwanted CVSS/CWE/status filters |
| `ietf_datatracker_tls_rfc_search` | Multi-control query (`params`) | IETF Datatracker search: `TLS 1.3`, RFCs only, By Group `tls` | Leaving Active/Expired Internet-Drafts checked, omitting `tls` group, filtering by Area/Author |
| `osv_pypi_cryptography_search` | Multi-control query (`params`) | OSV.dev filtered vulnerability list: ecosystem `PyPI`, query `cryptography` | Unfiltered all-ecosystem query, `npm`/`Go`/`Maven` ecosystems, empty query |
| `github_advisories_reviewed_pip_critical` | Multi-filter query | GitHub Advisory Database: `type:reviewed`, `ecosystem:pip`, `severity:critical` (any token order) | `type:malware`/`unreviewed`, `severity:high`, other ecosystems, extra keywords |
| `ccadb_mozilla_tls_server_auth_csv` | Dense registry (`params`) | CCADB Mozilla TLS Server Authentication CSV (`MozillaTLSServerAuthenticationCSV`) | Combined all-store TLS CSV, Apple/Chrome/Microsoft TLS CSVs, Mozilla S/MIME, PEM bundles |
| `nist_sp800_53r5_csf_pf_mappings_xlsx` | Dense portal download | NIST SP 800-53 Rev. 5 CSF & Privacy Framework mappings workbook (`csf-pf-to-sp800-53r5-mappings.xlsx`) | Main PDF, Rev. 4-to-5 comparison, Appendix J comparison, collaboration template, potential updates |
| `iana_tls_cipher_suites_csv` | Dense registry download | IANA TLS Parameters: TLS Cipher Suites CSV (`tls-parameters-4.csv`) | Full XML registry (`tls-parameters.xml`), neighboring sub-registries (`-2`, `-5`, `-8`, `-16`) |
| `mitre_cwe_view1000_research_concepts_csv` | Dense taxonomy download | MITRE CWE View 1000 (Research Concepts) zipped CSV (`1000.csv.zip`) | View 1000 XML (`views/1000.xml.zip`), View 699/1194 CSVs, full `cwec_latest.xml.zip`, XSD |
| `mitre_capec_view3000_domains_xml` | Dense taxonomy download | MITRE CAPEC View 3000 (Domains of Attack) zipped XML (`3000.xml.zip`) | View 3000 CSV (`3000.csv.zip`), View 1000 XML/CSV, full `capec_latest.xml` / `.zip` |
| `oasis_ubl_2_1_standard_zip` | Versioned archive download | OASIS UBL 2.1 Official Standard full ZIP package (`os-UBL-2.1/UBL-2.1.zip`) | Single-file `UBL-2.1.pdf`/`.html`/`.xml`, manifest text, UBL 2.0/2.2/2.3, committee drafts |
| `unicode_15_1_extracted_bidi_class_txt` | Versioned archive download | Unicode 15.1.0 `ucd/extracted/DerivedBidiClass.txt` | `latest`/15.0.0/16.0.0, top-level `UnicodeData.txt`, `UCD.zip`, neighboring extracted tables |

## Validation and scope boundaries

- **Evaluated outcome:** initiation of the qualifying HTTP `GET` request intercepted by ClawBench's Stage-1 CDP `Fetch.requestPaused` handler (`src/clawbench/runtime/runtime-server/server.py`). Interception intentionally fails the matched request once captured and does not assert file extraction or server-side rendering of search results.
- **Offline checks:** [`tests/test_software_and_internet_standards_suite.py`](../../tests/test_software_and_internet_standards_suite.py) validates all 12 `task.json` files against [`test-cases/task.schema.json`](../task.schema.json), mirrors `server.py`'s exact `url_pattern` + `method` + `params` matcher, checks 24 accepted URL variants, rejects 99 realistic near-miss URLs and non-`GET` methods, and verifies LF-normalized SHA-256 parity with [`tests/fixtures/software_and_internet_standards_live_captures.json`](../../tests/fixtures/software_and_internet_standards_live_captures.json).
- **Live UI interception:** every task was executed twice from scratch against the live public website using local Chrome over CDP attached to ClawBench's unmodified `src/clawbench/runtime/runtime-server/server.py` (`CLAWBENCH_RECORDING_MODE=none`), driving each portal's live UI controls until `server.py` wrote `interception.json`. All 24/24 trials matched cleanly with identical URLs across repeats.
- **Harbor compatibility:** `uv run clawbench-harbor-adapt --cases-dir test-cases/software-and-internet-standards` converts all 12 tasks cleanly.
- **Not covered here:** paid-model agent rollouts, Stage-2 LLM judging, and human timing studies. All portals are public, read-only, require no login or payment credentials, and presented no CAPTCHA or anti-bot gate during validation.

## Running

```bash
uv run clawbench-run test-cases/software-and-internet-standards/nist_cmvp_fips140_3_level3_hardware_search --human
```
