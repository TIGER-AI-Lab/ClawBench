"""Offline schema, URL-pattern, and target-fixture checks for the k12-education suite.

Each task's interceptor predicate must accept the requests a correct
completion issues, reject realistic near-miss requests on the same portal
(answer keys, mark schemes, adjacent papers, grade levels, exam sittings,
correlation guides, online viewers, or full-course archives), validate
against ``test-cases/task.schema.json``, remain mutually exclusive across
tasks, and match the recorded target URLs and task hashes.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

from clawbench.eval.edgebench_judge import _stage1_match

ROOT = Path(__file__).resolve().parents[1]
SUITE = ROOT / "test-cases" / "k12-education"
SCHEMA_PATH = ROOT / "test-cases" / "task.schema.json"
TARGETS = Path(__file__).resolve().parent / "fixtures" / "k12_education_targets.json"

CASES: dict[str, dict[str, list[str]]] = {
    "acara_naplan_2016_year7_numeracy_noncalc_pdf": {
        "accept": [
            "https://acaraweb.blob.core.windows.net/acaraweb/docs/default-source/assessment-and-reporting-publications/e6-naplan-2016-final-test-numeracy-year-7-(non-calc).pdf?sfvrsn=2",
            "https://acaraweb.blob.core.windows.net/acaraweb/docs/default-source/assessment-and-reporting-publications/e6-naplan-2016-final-test-numeracy-year-7-%28non-calc%29.pdf?sfvrsn=2",
            "https://acaraweb.blob.core.windows.net/acaraweb/docs/default-source/assessment-and-reporting-publications/e6-naplan-2016-final-test-numeracy-year-7-(non-calc).pdf",
        ],
        "reject": [
            "https://acaraweb.blob.core.windows.net/acaraweb/docs/default-source/assessment-and-reporting-publications/e5-naplan-2016-final-test-numeracy-year-7-(calc).pdf?sfvrsn=2",
            "https://acaraweb.blob.core.windows.net/acaraweb/docs/default-source/assessment-and-reporting-publications/naplan-2016-yr-7-paper-test-answers.pdf?sfvrsn=2",
            "https://acaraweb.blob.core.windows.net/acaraweb/docs/default-source/assessment-and-reporting-publications/e4-naplan-2016-final-test-reading-year-7.pdf?sfvrsn=2",
            "https://acaraweb.blob.core.windows.net/acaraweb/docs/default-source/assessment-and-reporting-publications/e3-naplan-2016-final-test-reading-magazine-year-7-(redacted-name-on-page-7).pdf?sfvrsn=2",
            "https://acaraweb.blob.core.windows.net/acaraweb/docs/default-source/assessment-and-reporting-publications/e2-naplan-2016-final-test-writing-year-7.pdf?sfvrsn=2",
            "https://acaraweb.blob.core.windows.net/acaraweb/docs/default-source/assessment-and-reporting-publications/e7-naplan-2016-final-test-language-conventions-year-7.pdf?sfvrsn=2",
            "https://acaraweb.blob.core.windows.net/acaraweb/docs/default-source/assessment-and-reporting-publications/e6-naplan-2016-final-test-numeracy-year-9-(non-calc).pdf?sfvrsn=2",
            "https://acaraweb.blob.core.windows.net/acaraweb/docs/default-source/assessment-and-reporting-publications/e5-naplan-2016-final-test-numeracy-year-5.pdf?sfvrsn=2",
        ],
    },
    "alberta_diploma_math30_1_formula_sheet_pdf": {
        "accept": [
            "https://www.alberta.ca/system/files/edc-diploma-math-30-1-formula-sheet.pdf",
            "https://alberta.ca/system/files/edc-diploma-math-30-1-formula-sheet.pdf",
        ],
        "reject": [
            "https://www.alberta.ca/system/files/edc-diploma-math-30-2-formula-sheet.pdf",
            "https://www.alberta.ca/system/files/ecc-math-30-1-info-bulletin.pdf",
            "https://www.alberta.ca/system/files/custom_downloaded_images/edc-mathematics-30-1-practice-test.pdf",
            "https://www.alberta.ca/system/files/custom_downloaded_images/ed-diploma-exam-math-30-1-released-Items-2019.pdf",
            "https://www.alberta.ca/system/files/custom_downloaded_images/edc-math30-1-assessment-standards-exemplars.pdf",
            "https://www.alberta.ca/system/files/ecc-guide-for-students-mathematics.pdf",
            "https://www.alberta.ca/system/files/custom_downloaded_images/edc-physics30-data-booklet.pdf",
        ],
    },
    "ap_calculus_bc_2025_frq_pdf": {
        "accept": [
            "https://apcentral.collegeboard.org/media/pdf/ap25-frq-calculus-bc.pdf",
        ],
        "reject": [
            "https://apcentral.collegeboard.org/media/pdf/ap25-sg-calculus-bc.pdf",
            "https://apcentral.collegeboard.org/media/pdf/ap25-cr-report-calculus-ab-bc.pdf",
            "https://apcentral.collegeboard.org/media/pdf/ap25-calculus-bc-scoring-statistics.pdf",
            "https://apcentral.collegeboard.org/media/pdf/ap25-calculus-bc-score-distributions.pdf",
            "https://apcentral.collegeboard.org/media/pdf/ap25-apc-calculus-bc-q1.pdf",
            "https://apcentral.collegeboard.org/media/pdf/ap26-frq-calculus-bc.pdf",
            "https://apcentral.collegeboard.org/media/pdf/ap24-frq-calculus-bc.pdf",
            "https://apcentral.collegeboard.org/media/pdf/ap25-frq-calculus-ab.pdf",
        ],
    },
    "aqa_gcse_math_2023_paper1_higher_pdf": {
        "accept": [
            "https://www.aqa.org.uk/files/sample-papers-and-mark-schemes.2023.june.AQA-83001H-QP-JUN23_PDF/fc9ef8262b581fcc2228663a1afda68985a45db0.pdf",
            "https://aqa.org.uk/files/sample-papers-and-mark-schemes.2023.june.AQA-83001H-QP-JUN23_PDF/fc9ef8262b581fcc2228663a1afda68985a45db0.pdf",
        ],
        "reject": [
            "https://www.aqa.org.uk/files/sample-papers-and-mark-schemes.2023.june.AQA-83001H-MS-JUN23_PDF/3b60d379dab28d26a1082c46e2ed156d13cfb5b9.pdf",
            "https://www.aqa.org.uk/files/sample-papers-and-mark-schemes.2023.june.AQA-83001F-MS-JUN23_PDF/9895aad847a086daf97cfe42b2994af21be7e293.pdf",
            "https://www.aqa.org.uk/files/sample-papers-and-mark-schemes.2023.june.AQA-83002H-MS-JUN23_PDF/246006cd02bf3948d20fd1a5ac680a96c4c35738.pdf",
            "https://www.aqa.org.uk/files/sample-papers-and-mark-schemes.2022.june.AQA-83001H-MS-JUN22_PDF/0e5f921d675d6ffc3ec2117ff6e207910af8c999.pdf",
            "https://www.aqa.org.uk/files/fHDU1dLPgDwvQhfFoL2Spm/e1b7736f029e91ae154d9a08fd85dfeed7d83e84.pdf",
            "https://www.aqa.org.uk/files/yEaOp7oZpygQdC2nzw7k0K/b4f9c894a1eee9782ad4decb22cc7bfa65d2bc93.pdf",
            "https://www.aqa.org.uk/files/2vT3LmcUzNO62qpl9Ik1ux/1233ce24afc243694455719b6ee7ef3995669b37.pdf",
        ],
    },
    "cambridge_igcse_0580_june2024_paper21_pdf": {
        "accept": [
            "https://www.cambridgeinternational.org/Images/569924-june-2024-question-paper-21.pdf",
            "https://cambridgeinternational.org/Images/569924-june-2024-question-paper-21.pdf",
        ],
        "reject": [
            "https://www.cambridgeinternational.org/Images/569920-june-2024-mark-scheme-paper-21.pdf",
            "https://www.cambridgeinternational.org/Images/569923-june-2024-question-paper-11.pdf",
            "https://www.cambridgeinternational.org/Images/569925-june-2024-question-paper-31.pdf",
            "https://www.cambridgeinternational.org/Images/671439-june-2024-question-paper-41.pdf",
            "https://www.cambridgeinternational.org/Images/569918-june-2024-examiner-report.pdf",
            "https://www.cambridgeinternational.org/Images/663664-2025-specimen-paper-2.pdf",
            "https://www.cambridgeinternational.org/Images/663672-2025-specimen-paper-2-mark-scheme.pdf",
        ],
    },
    "cemc_bcc_2025_grades7_8_contest_pdf": {
        "accept": [
            "https://cemc.uwaterloo.ca/sites/default/files/documents/2025/2025BCCContest7_8.pdf",
            "https://www.cemc.uwaterloo.ca/sites/default/files/documents/2025/2025BCCContest7_8.pdf",
        ],
        "reject": [
            "https://cemc.uwaterloo.ca/sites/default/files/documents/2026/2025BCCContest7_8.html",
            "https://cemc.uwaterloo.ca/sites/default/files/documents/2025/2025BCCContestSolutions7_8.pdf",
            "https://cemc.uwaterloo.ca/sites/default/files/documents/2025/2025BCCResults.pdf",
            "https://cemc.uwaterloo.ca/sites/default/files/documents/2025/2025BCCContest5_6.pdf",
            "https://cemc.uwaterloo.ca/sites/default/files/documents/2025/2025BCCContest9_10.pdf",
            "https://cemc.uwaterloo.ca/sites/default/files/documents/2026/2026BCCContest7_8.pdf",
            "https://cemc.uwaterloo.ca/sites/default/files/documents/2024/2024BCCContest7_8.pdf",
        ],
    },
    "govuk_ks2_2024_math_paper2_reasoning_pdf": {
        "accept": [
            "https://assets.publishing.service.gov.uk/media/664dc7b6f34f9b5a56adcc33/STA248818e_2024_ks2_mathematics_Paper2_reasoning.pdf",
        ],
        "reject": [
            "https://assets.publishing.service.gov.uk/media/664dc7a9bd01f5ed32794027/STA248817e_2024_ks2_mathematics_Paper1_arithmetic.pdf",
            "https://assets.publishing.service.gov.uk/media/664dc7c14f29e1d07fadcc6f/STA248819e_2024_ks2_mathematics_Paper3_reasoning.pdf",
            "https://assets.publishing.service.gov.uk/media/664dc7f64f29e1d07fadcc71/STA248831e_2024_ks2_mathematics_Administering_Paper2_reasoning.pdf",
            "https://assets.publishing.service.gov.uk/media/664dc7ecb7249a4c6e9d393b/STA248830e_2024_ks2_mathematics_Administering_Paper1_arithmetic.pdf",
            "https://assets.publishing.service.gov.uk/media/664dc803b7249a4c6e9d393d/STA248832e_2024_ks2_mathematics_Administering_Paper3_reasoning.pdf",
            "https://assets.publishing.service.gov.uk/media/664dc7cdbd01f5ed3279402a/STA248820e_2024_ks2_mathematics_Mark_schemes.pdf",
        ],
    },
    "idoe_grade6_math_2023_standards_pdf": {
        "accept": [
            "https://media.doe.in.gov/standards/indiana-academic-standards-grade-6-mathematics.pdf",
        ],
        "reject": [
            "https://www.in.gov/doe/students/indiana-academic-standards/files/2026%20Indiana%20Academic%20Standards%20-%20Grade%206%20Mathematics.pdf",
            "https://www.in.gov/doe/students/indiana-academic-standards/files/2026-2023-ias-correlation-guide-mathematics-grade6.pdf",
            "https://www.in.gov/doe/files/Grade-6-Math-2023-IAS-CCSS-Correlation-Guide.pdf",
            "https://media.doe.in.gov/standards/indiana-academic-standards-grade-5-mathematics.pdf",
            "https://media.doe.in.gov/standards/indiana-academic-standards-grade-7-mathematics.pdf",
            "https://media.doe.in.gov/standards/indiana-academic-standards-kindergarten-mathematics.pdf",
        ],
    },
    "mit_ocw_hs_calculus_derivatives_pdf": {
        "accept": [
            "https://ocw.mit.edu/courses/res-18-005-highlights-of-calculus-spring-2010/49176758ccc55fb87ef097fda2bca7ed_MITRES18_05S10_Big_Picture_Derivatives.pdf",
        ],
        "reject": [
            "https://ocw.mit.edu/courses/res-18-005-highlights-of-calculus-spring-2010/res.18-005-spring-2010.zip",
            "https://ocw.mit.edu/courses/res-18-005-highlights-of-calculus-spring-2010/a5aacef117d00f9b80b95533a8c7f5a0_MITRES18_05S10_Big_Picture_Calculus.pdf",
            "https://ocw.mit.edu/courses/res-18-005-highlights-of-calculus-spring-2010/2548145d00f0fb979b65bb6c08ceeb6a_MITRES18_05S10_Big_Picture_Integrals.pdf",
            "https://ocw.mit.edu/courses/res-18-005-highlights-of-calculus-spring-2010/74e213d46fc146692bc5d60223e610eb_MITRES18_05S10_Chains_fgx_Chain_Rule.pdf",
            "https://ocw.mit.edu/courses/res-18-005-highlights-of-calculus-spring-2010/618734d60a968b2b1cb2d8c8f0a80ef0_MITRES18_05S10_Der_sin_x_and_cos_x.pdf",
            "https://ocw.mit.edu/courses/res-18-005-highlights-of-calculus-spring-2010/194bd4a2021dc158ae732a64b74b55d2_MITRES18_05S10_Paper_3.pdf",
            "https://ocw.mit.edu/courses/res-18-005-highlights-of-calculus-spring-2010/resources/big-picture-derivatives/",
        ],
    },
    "phet_circuit_dc_offline_html": {
        "accept": [
            "https://phet.colorado.edu/sims/html/circuit-construction-kit-dc/latest/circuit-construction-kit-dc_en.html?download",
            "https://phet.colorado.edu/sims/html/circuit-construction-kit-dc/latest/circuit-construction-kit-dc_en.html?download=1",
            "https://phet.colorado.edu/sims/html/circuit-construction-kit-dc/latest/circuit-construction-kit-dc_en.html?download=true",
        ],
        "reject": [
            "https://phet.colorado.edu/sims/html/circuit-construction-kit-dc/latest/circuit-construction-kit-dc_all.html",
            "https://phet.colorado.edu/sims/html/circuit-construction-kit-dc/latest/circuit-construction-kit-dc_en.html",
            "https://phet.colorado.edu/sims/html/circuit-construction-kit-dc-virtual-lab/latest/circuit-construction-kit-dc-virtual-lab_en.html?download",
            "https://phet.colorado.edu/sims/html/circuit-construction-kit-dc/latest/circuit-construction-kit-dc_es.html?download",
            "https://phet.colorado.edu/sims/html/circuit-construction-kit-ac/latest/circuit-construction-kit-ac_en.html?download",
            "https://phet.colorado.edu/teachers-guide/circuit-construction-kit-dc-html-guide_en.pdf",
            "https://phet.colorado.edu/sims/circuit-construction-kit/circuit-construction-kit-dc_en.jar",
        ],
    },
    "sqa_higher_math_2024_paper1_noncalc_pdf": {
        "accept": [
            "https://sqa.org.uk/pastpapers/papers/papers/2024/NH_Mathematics_Paper1-Non-calculator_2024.pdf",
            "https://www.sqa.org.uk/pastpapers/papers/papers/2024/NH_Mathematics_Paper1-Non-calculator_2024.pdf",
        ],
        "reject": [
            "https://sqa.org.uk/pastpapers/papers/papers/2024/NH_Mathematics_Paper1-Non-calculator-Answer-booklet_2024.pdf",
            "https://sqa.org.uk/pastpapers/papers/papers/2024/NH_Mathematics_Paper2_2024.pdf",
            "https://sqa.org.uk/pastpapers/papers/papers/2024/NH_Mathematics_Paper2-Answer-booklet_2024.pdf",
            "https://sqa.org.uk/pastpapers/papers/instructions/2024/mi_NH_Mathematics_Paper-1-Non-calculator_2024.pdf",
            "https://sqa.org.uk/pastpapers/papers/instructions/2024/mi_NH_Mathematics_Paper-2_2024.pdf",
            "https://sqa.org.uk/pastpapers/papers/papers/2023/NH_Mathematics_Paper1-Non-calculator_2023.pdf",
            "https://sqa.org.uk/pastpapers/papers/papers/2025/NH_Mathematics_Paper1-Non-calculator_2025.pdf",
            "https://sqa.org.uk/pastpapers/papers/papers/2024/N5_Mathematics_Paper1-Non-calculator_2024.pdf",
        ],
    },
    "tea_staar_2025_grade8_science_rationale_pdf": {
        "accept": [
            "https://tea.texas.gov/data-reports/staar/released-test-questions/2025-staar-science-8-rationale.pdf",
            "https://www.tea.texas.gov/data-reports/staar/released-test-questions/2025-staar-science-8-rationale.pdf",
        ],
        "reject": [
            "https://tea.texas.gov/data-reports/staar/released-test-questions/2025-staar-science-8-answer-key.pdf",
            "https://tea.texas.gov/data-reports/staar/released-test-questions/2025-staar-8-science-student-expectations.xlsx",
            "https://tea.texas.gov/data-reports/staar/released-test-questions/2025-staar-math-8-rationale.pdf",
            "https://tea.texas.gov/data-reports/staar/released-test-questions/2025-staar-rla-8-rationale.pdf",
            "https://tea.texas.gov/data-reports/staar/released-test-questions/2025-staar-social-studies-8-rationale.pdf",
            "https://tea.texas.gov/data-reports/staar/released-test-questions/2025-staar-science-5-rationale.pdf",
            "https://tea.texas.gov/data-reports/staar/released-test-questions/2026-staar-science-8-rationale.pdf",
            "https://tea.texas.gov/data-reports/staar/released-test-questions/2024-staar-science-8-rationale.pdf",
        ],
    },
}


def task_path(name: str) -> Path:
    return SUITE / name / "task.json"


def load(name: str) -> dict:
    return json.loads(task_path(name).read_text(encoding="utf-8"))


def matches(task: dict, url: str, method: str = "GET") -> bool:
    return _stage1_match({"url": url, "method": method}, task["eval_schema"])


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
    for url in CASES[name]["accept"]:
        assert not matches(task, url, method="POST"), f"{name} should reject POST {url}"


def test_predicates_are_mutually_exclusive() -> None:
    tasks = {name: load(name) for name in CASES}
    for name, case in CASES.items():
        for url in case["accept"]:
            for other_name, other_task in tasks.items():
                if other_name == name:
                    continue
                assert not matches(other_task, url), (
                    f"{other_name} unexpectedly matched {name} URL {url}"
                )


def test_recorded_targets_match_and_hashes_are_current() -> None:
    targets = json.loads(TARGETS.read_text(encoding="utf-8"))
    assert sorted(targets) == sorted(CASES)
    for name, target in targets.items():
        assert set(target) == {"method", "task_json_sha256", "url"}, name
        tpath = task_path(name)
        normalized_bytes = tpath.read_bytes().replace(b"\r\n", b"\n")
        expected_sha = hashlib.sha256(normalized_bytes).hexdigest()
        assert target["task_json_sha256"] == expected_sha, f"stale hash for {name}"
        assert matches(load(name), target["url"], target["method"]), name
