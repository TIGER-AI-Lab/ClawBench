# Healthcare public-portal workflows

This proposed category contains 12 public-portal healthcare retrieval workflows across clinical trial registries, FDA drug labeling and product directories, NIH drug and patient-information portals, CMS provider registries, UK/EU clinical and medicines agencies, rare-disease catalogs, clinical genomics, and biomedical literature. Released V1/V2 corpora and framework code are unchanged.

Each portal places the requested artifact beside plausible near-misses on the same entry or download view: CSV or FHIR exports beside Study JSON, SPL ZIP/XML packages beside prescribing-information PDFs, earlier label revisions or approval letters beside a specific supplemental label, Excel archives beside tab-delimited text directories, legacy API versions beside v2.1 endpoints, non-English or other product editions beside English Product 1, and GRCh37 or index files beside the primary GRCh38 ClinVar VCF.

| Workflow | Target artifact | Key near-misses excluded |
|---|---|---|
| `clinicaltrials_pfizer_covid_study_json` | ClinicalTrials.gov `NCT04368728` full study record in JSON (`format=json`) | CSV (`format=csv`), FHIR JSON (`format=fhir.json`), HTML study page, other trials (`NCT04470427`) |
| `dailymed_ozempic_prescribing_pdf` | NIH DailyMed Ozempic / Rybelsus (`setid=27f15fac-7d98-4114-a2ec-92494a91da98`) prescribing-information PDF (`type=pdf`) | SPL ZIP (`type=zip`), SPL XML (`/services/v2/spls/...xml`), HTML `drugInfo.cfm`, other set IDs |
| `drugsatfda_ozempic_2023_label_pdf` | Drugs@FDA Ozempic (`NDA 209637`) September 2023 supplemental label PDF (`209637s020s021lbl.pdf`) | Approval letters (`...ltr.pdf`), earlier/later label revisions (`s000lbl.pdf`, `2025/...`), reviews |
| `fda_orange_book_current_zip` | FDA Orange Book compressed Data Files ZIP (`media/76860/download`) | Cumulative Supplement PDF, Annual Edition PDF, web search form, other FDA media IDs |
| `fda_ndc_directory_text_zip` | FDA National Drug Code (NDC) Directory tab-delimited text ZIP (`ndctext.zip`) | Excel ZIP (`ndcxls.zip`), unfinished-drug archives, online search page |
| `nppes_npi_provider_record_json` | CMS NPPES NPI Registry v2.1 record for NPI `1003000126` (`version=2.1&number=1003000126`) | Legacy `version=2.0`, other NPI numbers, wildcard name queries, HTML `/search` |
| `nice_ng28_type2_diabetes_guideline_pdf` | NICE UK Guideline `NG28` (*Type 2 diabetes in adults: management*) full PDF (`1837338615493`) | Visual summaries, equality impact assessments, HTML chapters, Type 1 guideline `NG17` |
| `ema_human_veterinary_medicines_xlsx` | EMA consolidated medicines Excel report (`medicines-output-medicines-report_en.xlsx`) | Orphan designations report, post-authorisation report, herbal medicines report, HTML pages |
| `orphadata_rare_diseases_en_xml` | Orphadata / Orphanet Product 1 English XML (`en_product1.xml`) | Other languages (`fr_product1.xml`, `de_product1.xml`), other products (`en_product4.xml`, `en_product6.xml`), HTML |
| `clinvar_grch38_variants_vcf_gz` | NCBI ClinVar GRCh38 primary VCF archive (`vcf_GRCh38/clinvar.vcf.gz`) | GRCh37 (`vcf_GRCh37/`), `.md5`, `.tbi`, `clinvar_papu.vcf.gz`, dated snapshots, `variant_summary.txt.gz` |
| `medlineplus_connect_e119_json` | NIH MedlinePlus Connect ICD-10-CM `E11.9` JSON response (`knowledgeResponseType=application/json`) | Default XML/Atom response, ICD-9-CM / SNOMED CT OIDs, other codes (`E10.9`, `I10`) |
| `pubmed_efetch_pmid33301246_xml` | NIH NCBI PubMed `efetch.fcgi` XML for PMID `33301246` (`db=pubmed&id=33301246&retmode=xml`) | `db=pmc`, `esummary.fcgi`, non-XML `retmode`, HTML PubMed page, other PMIDs (`33378609`) |

## Validation and scope boundaries

- **Evaluated outcome:** initiation of the qualifying HTTP `GET` request intercepted by ClawBench's Stage-1 CDP `Fetch.requestPaused` handler (`runtime-server/server.py`). As with other request-initiation suites, interception intentionally fails the network transfer once matched and does not assert post-download file extraction.
- **Offline checks:** [`tests/test_healthcare_suite.py`](../../tests/test_healthcare_suite.py) validates all 12 `task.json` files against [`test-cases/task.schema.json`](../task.schema.json), checks accepted URL variants, rejects realistic near-miss URLs and wrong HTTP methods, and verifies SHA-256 parity with [`tests/fixtures/healthcare_live_captures.json`](../../tests/fixtures/healthcare_live_captures.json).
- **Live endpoint verification:** every target URL was verified twice against the live public portal (HTTP `200`/`206`) with no login, payment credentials, or CAPTCHA gate.
- **Not covered here:** paid-model agent rollouts, Stage-2 LLM judging, and human timing studies.

## Running

```bash
uv run clawbench-run test-cases/healthcare/clinicaltrials_pfizer_covid_study_json --human
```
