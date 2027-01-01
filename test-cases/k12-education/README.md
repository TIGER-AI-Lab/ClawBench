# K-12 education resource retrieval workflows

This proposed category contains 12 public-portal browser workflows across primary, middle school, and high school education portals: standardized exam archives, curriculum standards, open high school courseware, interactive STEM simulations, and computing contests. Released V1/V2 corpora and framework code are unchanged.

Each portal places the requested resource next to plausible near-misses on the same page: non-calculator papers beside calculator papers, question papers beside mark schemes or answer booklets, Higher tier beside Foundation tier, current standards beside correlation guides or later drafts, offline simulation files beside online players, and topic worksheets beside full-course archives.

| Workflow | Target artifact | Key near-misses excluded |
|---|---|---|
| `acara_naplan_2016_year7_numeracy_noncalc_pdf` | ACARA NAPLAN 2016 Year 7 Numeracy (non-calculator) final test PDF | Calculator-allowed numeracy, paper test answers, reading magazine, reading/writing/language conventions, Years 5 and 9 |
| `alberta_diploma_math30_1_formula_sheet_pdf` | Alberta Education Diploma Exam Mathematics 30-1 Formula Sheet PDF | Mathematics 30-2 Formula Sheet, Information Bulletin, practice tests, released items, exemplars, Physics 30 Data Booklet |
| `ap_calculus_bc_2025_frq_pdf` | College Board 2025 AP Calculus BC Free-Response Questions PDF | Scoring Guidelines, Chief Reader Report, scoring statistics, score distributions, sample responses, 2026/2024 FRQs, Calculus AB |
| `aqa_gcse_math_2023_paper1_higher_pdf` | AQA GCSE Mathematics (8300) June 2023 Higher Paper 1 (Non-calculator) Question paper PDF | Higher and Foundation Mark schemes, Foundation tier papers, Paper 2 (Calculator), June 2022/2025 and November sittings |
| `cambridge_igcse_0580_june2024_paper21_pdf` | Cambridge IGCSE Mathematics (0580) June 2024 Extended Question Paper 21 PDF | Mark Scheme Paper 21, Core Papers 11/31, Extended Paper 41, Examiner Report, 2025 Specimen Papers |
| `cemc_bcc_2025_grades7_8_contest_pdf` | University of Waterloo CEMC 2025 Beaver Computing Challenge Grades 7/8 contest PDF | HTML contest preview, Solutions PDF, Results PDF, Grades 5/6 and 9/10 papers, 2026/2024 contests |
| `govuk_ks2_2024_math_paper2_reasoning_pdf` | UK STA (GOV.UK) 2024 Key Stage 2 Mathematics Paper 2: Reasoning test paper PDF | Paper 1: Arithmetic, Paper 3: Reasoning, Administering Paper 1/2/3 guides, Mark schemes |
| `idoe_grade6_math_2023_standards_pdf` | Indiana DOE 2023 Indiana Academic Standards for Grade 6 Mathematics PDF | 2026 Grade 6 standards, 2026-2023 IAS Correlation Guide, 2023 IAS-CCSS Correlation Guide, Grades 5 and 7 |
| `mit_ocw_hs_calculus_derivatives_pdf` | MIT OpenCourseWare Highlights of Calculus (RES.18-005) Big Picture of Derivatives PDF | Full course ZIP archive, Big Picture Calculus, Big Picture of Integrals, Chain Rule, other topic PDFs, web resource page |
| `phet_circuit_dc_offline_html` | PhET Circuit Construction Kit: DC English offline HTML5 file (`?download`) | Online simulator (`_all.html`), Virtual Lab and AC variants, Spanish locale, teacher guide PDF, legacy Java JAR |
| `sqa_higher_math_2024_paper1_noncalc_pdf` | SQA 2024 Higher Mathematics Paper 1 (Non-Calculator) question paper PDF | Paper 1 answer booklet, Paper 2 and answer booklet, marking instructions, National 5, 2023/2025 papers |
| `tea_staar_2025_grade8_science_rationale_pdf` | Texas Education Agency 2025 STAAR Grade 8 Science Item Rationale PDF | Grade 8 Science answer key, Student Expectations XLSX, Math/RLA/Social Studies rationales, Grade 5, 2026/2024 |

## Validation and scope boundaries

- **Evaluated outcome:** initiation of the qualifying HTTP `GET` request intercepted by ClawBench's Stage-1 CDP `Fetch.requestPaused` handler (`runtime-server/server.py`). Interception intentionally fails the transfer once matched and does not verify post-download file persistence. Note that `server.py` logs non-matching requests to `requests.jsonl` and continues until the first matching request, and Stage 2 judges only that intercepted request, so clicking near-miss links before the target is not penalized by the current scorer.
- **Direct HTTPS verification (2027-01-01):** each of the 12 target URLs and its starting landing page was fetched directly over HTTPS without driving a browser. All 12 target URLs returned HTTP 200, each target filename appeared in its landing page HTML, and each downloaded file's content was confirmed against its task instruction (page-1 text on 10 of 11 PDFs, visual cover check on page 1 plus page-2 text for Indiana DOE, page-2 course attribution for MIT OCW, and `<title>` plus English `locale = 'en'` metadata for the PhET offline HTML5 file).
- **Offline URL-pattern checks:** [`tests/test_k12_education_suite.py`](../../tests/test_k12_education_suite.py) validates all 12 `task.json` files against [`test-cases/task.schema.json`](../task.schema.json) and exercises ClawBench's Stage-1 matcher (`_stage1_match` in `src/clawbench/eval/edgebench_judge.py`) across 22 accepted URL variants, 86 near-miss URLs, 22 wrong-method (`POST`) requests, and 242 cross-task pairs, while verifying LF-normalized SHA-256 parity with [`tests/fixtures/k12_education_targets.json`](../../tests/fixtures/k12_education_targets.json).
- **Not covered here:** live browser or CDP interception runs, paid-model agent rollouts, Stage-2 LLM judging, and human timing studies. All 12 portals were publicly accessible over HTTPS without login, payment credentials, or CAPTCHA gates on 2027-01-01.

## Running

```bash
uv run clawbench-run test-cases/k12-education/ap_calculus_bc_2025_frq_pdf --human
```
