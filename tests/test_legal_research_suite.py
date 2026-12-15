"""Offline checks for the legal-research task suite.

Every task's eval_schema is checked against the real request its site sent
when the task was run in the ClawBench runtime (tests/fixtures/
legal_research_live_captures.json), against variants a correct agent could
reasonably produce, and against near misses that must not count: the wrong
version or date, a sibling document, a missing filter, or the same request
with relevance ordering or the default date range.
"""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

from clawbench.eval.edgebench_judge import _stage1_match
from clawbench.runner.run_support.task import validate_task_data
from clawbench.utils.paths import asset_path

SUITE = asset_path("test-cases", "legal-research")
CAPTURES = json.loads(
    (
        Path(__file__).parent / "fixtures" / "legal_research_live_captures.json"
    ).read_text(encoding="utf-8")
)


def _load() -> dict[str, dict]:
    if not SUITE.is_dir():
        pytest.skip("legal-research suite not bundled")
    return {
        p.parent.name: json.loads(p.read_text(encoding="utf-8"))
        for p in sorted(SUITE.glob("*/task.json"))
    }


TASKS = _load()
NAMES = sorted(TASKS)


def match(name: str, url: str, method: str = "GET", body: object = None) -> bool:
    return _stage1_match(
        {"url": url, "method": method, "body": body}, TASKS[name]["eval_schema"]
    )


def captured_url(name: str) -> str:
    return copy.deepcopy(CAPTURES[name]["request"])["url"]


def swap(url: str, old: str, new: str) -> str:
    assert old in url, (old, url)
    return url.replace(old, new, 1)


# --------------------------------------------------------------------------
# Shape
# --------------------------------------------------------------------------


def test_suite_has_twelve_tasks_across_seven_sources() -> None:
    assert len(TASKS) == 12
    sources = {t["metadata"]["source"] for t in TASKS.values()}
    assert sources == {
        "eCFR",
        "GovInfo",
        "Federal Register",
        "Ontario e-Laws",
        "Supreme Court of the United States",
        "CourtListener",
        "SEC EDGAR",
    }
    ids = [t["metadata"]["task_id"] for t in TASKS.values()]
    assert len(set(ids)) == 12 and all(640001 <= i <= 640012 for i in ids)


@pytest.mark.parametrize("name", NAMES)
def test_task_validates_against_schema_and_runner(name: str) -> None:
    task = TASKS[name]
    schema = json.loads(
        asset_path("test-cases", "task.schema.json").read_text(encoding="utf-8")
    )
    assert list(Draft202012Validator(schema).iter_errors(task)) == []
    assert validate_task_data(task, Path(name) / "task.json") is task
    assert task["instruction"].startswith("Open https://")
    assert task["metadata"]["metaclass"] == "legal-research"


def test_every_task_has_a_live_capture() -> None:
    assert set(CAPTURES) == set(TASKS)
    assert all(c["intercepted"] is True for c in CAPTURES.values())


# --------------------------------------------------------------------------
# The real request each site sent is accepted, and only by its own task
# --------------------------------------------------------------------------


@pytest.mark.parametrize("name", NAMES)
def test_live_capture_matches(name: str) -> None:
    req = CAPTURES[name]["request"]
    assert match(name, req["url"], req["method"], req["body"])


@pytest.mark.parametrize("name", NAMES)
def test_live_capture_matches_no_other_task(name: str) -> None:
    req = CAPTURES[name]["request"]
    for other in NAMES:
        if other != name:
            assert not match(other, req["url"], req["method"], req["body"]), other


@pytest.mark.parametrize("name", NAMES)
def test_wrong_method_is_rejected(name: str) -> None:
    req = CAPTURES[name]["request"]
    assert not match(name, req["url"], "POST", req["body"])


# --------------------------------------------------------------------------
# eCFR: point in time and comparison
# --------------------------------------------------------------------------

ECFR_SECTION = "https://www.ecfr.gov/on/2019-01-01/title-21/chapter-I/subchapter-B/part-101/subpart-A/section-101.9"


@pytest.mark.parametrize(
    "url",
    [
        ECFR_SECTION,
        "https://www.ecfr.gov/on/2019-01-01/title-21/section-101.9",
        "https://www.ecfr.gov/on/2019-01-01/title-21/part-101/section-101.9",
        ECFR_SECTION + "?toc=1",
    ],
)
def test_ecfr_point_in_time_accepts_equivalent_paths(url: str) -> None:
    assert match("ecfr_section_point_in_time", url)


@pytest.mark.parametrize(
    "url",
    [
        swap(ECFR_SECTION, "/on/2019-01-01/", "/current/"),
        swap(ECFR_SECTION, "2019-01-01", "2019-01-02"),
        swap(ECFR_SECTION, "2019-01-01", "2018-12-31"),
        "https://www.ecfr.gov/on/2019-01-01/title-21/chapter-I/subchapter-B/part-101",
        swap(ECFR_SECTION, "section-101.9", "section-101.90"),
        swap(ECFR_SECTION, "section-101.9", "section-101.4"),
    ],
)
def test_ecfr_point_in_time_rejects_near_misses(url: str) -> None:
    assert not match("ecfr_section_point_in_time", url)


def test_ecfr_compare_accepts_either_order() -> None:
    url = captured_url("ecfr_compare_two_dates")
    assert match(
        "ecfr_compare_two_dates",
        swap(url, "2024-12-31/to/2024-01-01", "2024-01-01/to/2024-12-31"),
    )


@pytest.mark.parametrize(
    "old,new",
    [
        ("/compare/2024-12-31/to/2024-01-01", "/compare/2024-12-31/to/2023-01-01"),
        ("/compare/2024-12-31/to/2024-01-01", "/on/2024-12-31"),
        ("section-1910.1200", "section-1910.1201"),
        ("title-29", "title-30"),
    ],
)
def test_ecfr_compare_rejects_near_misses(old: str, new: str) -> None:
    assert not match(
        "ecfr_compare_two_dates", swap(captured_url("ecfr_compare_two_dates"), old, new)
    )


# --------------------------------------------------------------------------
# GovInfo and the printed Federal Register: the exact document file
# --------------------------------------------------------------------------

DOCS = {
    "govinfo_cfr_annual_edition_part_pdf": [
        (
            "CFR-2020-title21-vol2/pdf/CFR-2020-title21-vol2-part101.pdf",
            "CFR-2021-title21-vol2/pdf/CFR-2021-title21-vol2-part101.pdf",
        ),
        ("CFR-2020-title21-vol2-part101.pdf", "CFR-2020-title21-vol2.pdf"),
        ("CFR-2020-title21-vol2-part101.pdf", "CFR-2020-title21-vol2-sec101-9.pdf"),
        (
            "/pdf/CFR-2020-title21-vol2-part101.pdf",
            "/xml/CFR-2020-title21-vol2-part101.xml",
        ),
    ],
    "govinfo_public_law_pdf": [
        (
            "PLAW-117publ167/pdf/PLAW-117publ167.pdf",
            "BILLS-117hr4346enr/pdf/BILLS-117hr4346enr.pdf",
        ),
        (
            "PLAW-117publ167/pdf/PLAW-117publ167.pdf",
            "PLAW-117publ167/html/PLAW-117publ167.htm",
        ),
        (
            "PLAW-117publ167/pdf/PLAW-117publ167.pdf",
            "PLAW-117publ169/pdf/PLAW-117publ169.pdf",
        ),
    ],
    "govinfo_bill_as_introduced_pdf": [
        (
            "BILLS-117hr3684ih/pdf/BILLS-117hr3684ih.pdf",
            "BILLS-117hr3684enr/pdf/BILLS-117hr3684enr.pdf",
        ),
        (
            "BILLS-117hr3684ih/pdf/BILLS-117hr3684ih.pdf",
            "BILLS-117hr3684eh/pdf/BILLS-117hr3684eh.pdf",
        ),
        (
            "BILLS-117hr3684ih/pdf/BILLS-117hr3684ih.pdf",
            "BILLS-117hr3684eas/pdf/BILLS-117hr3684eas.pdf",
        ),
        (
            "BILLS-117hr3684ih/pdf/BILLS-117hr3684ih.pdf",
            "PLAW-117publ58/pdf/PLAW-117publ58.pdf",
        ),
    ],
    "federal_register_printed_rule_pdf": [
        ("FR-2024-04-26/pdf/2024-07773.pdf", "FR-2023-03-29/pdf/2023-05471.pdf"),
        (
            "https://www.govinfo.gov/content/pkg/FR-2024-04-26/pdf/2024-07773.pdf",
            "https://public-inspection.federalregister.gov/2024-07773.pdf",
        ),
    ],
}


@pytest.mark.parametrize(
    "name,old,new", [(n, o, w) for n, pairs in DOCS.items() for o, w in pairs]
)
def test_document_tasks_reject_sibling_documents(name: str, old: str, new: str) -> None:
    assert not match(name, swap(captured_url(name), old, new))


@pytest.mark.parametrize("name", sorted(DOCS))
def test_document_tasks_accept_a_query_or_fragment(name: str) -> None:
    assert match(name, captured_url(name) + "#page=1")


# --------------------------------------------------------------------------
# Federal Register search: term, agency, type and year together
# --------------------------------------------------------------------------

FR_RAW = (
    "https://www.federalregister.gov/documents/search?conditions[term]=PFAS"
    "&conditions[agencies][]=environmental-protection-agency&conditions[type][]=RULE"
)


@pytest.mark.parametrize(
    "url",
    [
        FR_RAW + "&conditions[publication_date][year]=2023",
        FR_RAW
        + "&conditions[publication_date][gte]=01/01/2023&conditions[publication_date][lte]=12/31/2023",
        FR_RAW
        + "&conditions[publication_date][lte]=12%2F31%2F2023&conditions[publication_date][gte]=01%2F01%2F2023",
    ],
)
def test_federal_register_search_accepts_equivalent_date_forms(url: str) -> None:
    assert match("federal_register_filtered_search", url)


@pytest.mark.parametrize(
    "old,new",
    [
        ("%5Btype%5D%5B%5D=RULE", "%5Btype%5D%5B%5D=PRORULE"),
        ("environmental-protection-agency", "food-and-drug-administration"),
        ("%5Byear%5D=2023", "%5Byear%5D=2024"),
        ("%5Byear%5D=2023", "%5Byear%5D="),
        ("term%5D=PFAS", "term%5D=PFOA"),
    ],
)
def test_federal_register_search_rejects_a_wrong_filter(old: str, new: str) -> None:
    assert not match(
        "federal_register_filtered_search",
        swap(captured_url("federal_register_filtered_search"), old, new),
    )


def test_federal_register_search_rejects_an_extra_document_type() -> None:
    url = (
        captured_url("federal_register_filtered_search")
        + "&conditions%5Btype%5D%5B%5D=PRORULE"
    )
    assert not match("federal_register_filtered_search", url)


# --------------------------------------------------------------------------
# Ontario e-Laws: the version in force on the day
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    "name,path",
    [
        ("ontario_elaws_statute_point_in_time", "90m56/v26"),
        ("ontario_elaws_version_period_boundary", "06r17/v31"),
    ],
)
def test_elaws_accepts_page_and_api_request(name: str, path: str) -> None:
    assert match(name, f"https://www.ontario.ca/laws/statute/{path}")
    assert match(
        name,
        f"https://www.ontario.ca/laws/api/v2/legislation/en/doc-search/statute/{path}",
    )


@pytest.mark.parametrize(
    "name,url",
    [
        (
            "ontario_elaws_statute_point_in_time",
            "https://www.ontario.ca/laws/statute/90m56",
        ),
        (
            "ontario_elaws_statute_point_in_time",
            "https://www.ontario.ca/laws/statute/90m56/v25",
        ),
        (
            "ontario_elaws_statute_point_in_time",
            "https://www.ontario.ca/laws/statute/90m56/v260",
        ),
        (
            "ontario_elaws_statute_point_in_time",
            "https://www.ontario.ca/laws/statute/90f31/v26",
        ),
        # v30 ends on December 31, 2017, the day before the requested date
        (
            "ontario_elaws_version_period_boundary",
            "https://www.ontario.ca/laws/statute/06r17/v30",
        ),
        (
            "ontario_elaws_version_period_boundary",
            "https://www.ontario.ca/laws/statute/06r17/v32",
        ),
        (
            "ontario_elaws_version_period_boundary",
            "https://www.ontario.ca/laws/statute/06r17",
        ),
    ],
)
def test_elaws_rejects_other_versions(name: str, url: str) -> None:
    assert not match(name, url)


# --------------------------------------------------------------------------
# Supreme Court docket
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    "url,ok",
    [
        (
            "https://www.supremecourt.gov/docket/docketfiles/html/public/22-451.html",
            True,
        ),
        (
            "https://www.supremecourt.gov/search.aspx?filename=/docket/docketfiles/html/public/22-1219.html",
            False,
        ),
        (
            "https://www.supremecourt.gov/search.aspx?filename=/docket/docketfiles/html/public/22-4510.html",
            False,
        ),
        ("https://www.supremecourt.gov/opinions/23pdf/22-451_7m58.pdf", False),
    ],
)
def test_supreme_court_docket(url: str, ok: bool) -> None:
    assert match("supreme_court_docket_by_number", url) is ok


# --------------------------------------------------------------------------
# CourtListener and EDGAR: every filter, exact phrase, encodings
# --------------------------------------------------------------------------


def test_courtlistener_accepts_plus_encoding_and_iso_dates() -> None:
    url = (
        "https://www.courtlistener.com/?q=%22qualified+immunity%22&type=o&order_by=dateFiled+desc"
        "&court=scotus&filed_after=2020-01-01&filed_before=2022-12-31"
    )
    assert match("courtlistener_supreme_court_opinion_search", url)


@pytest.mark.parametrize(
    "old,new",
    [
        ("order_by=dateFiled%20desc", "order_by=score%20desc"),
        ("order_by=dateFiled%20desc", "order_by=dateFiled%20asc"),
        ("type=o", "type=oa"),
        ("type=o", "type=r"),
        ("court=scotus", "court=scotus%20ca9"),
        ("q=%22qualified%20immunity%22", "q=qualified%20immunity"),
        ("filed_after=01%2F01%2F2020", "filed_after=01%2F01%2F2021"),
        ("filed_before=12%2F31%2F2022", "filed_before=12%2F31%2F2023"),
    ],
)
def test_courtlistener_rejects_a_wrong_filter(old: str, new: str) -> None:
    url = captured_url("courtlistener_supreme_court_opinion_search")
    assert not match("courtlistener_supreme_court_opinion_search", swap(url, old, new))


def test_courtlistener_rejects_a_missing_date_filter() -> None:
    url = captured_url("courtlistener_supreme_court_opinion_search")
    assert not match(
        "courtlistener_supreme_court_opinion_search",
        swap(url, "&filed_after=01%2F01%2F2020", ""),
    )


@pytest.mark.parametrize(
    "old,new",
    [
        ("&forms=8-K", ""),
        ("forms=8-K", "forms=10-K"),
        ("forms=8-K", "forms=8-K,10-K"),
        ("q=%22cybersecurity%20incident%22", "q=cybersecurity%20incident"),
        ("startdt=2024-01-01", "startdt=2023-01-01"),
        ("enddt=2024-06-30", "enddt=2024-12-31"),
    ],
)
def test_edgar_rejects_a_wrong_filter(old: str, new: str) -> None:
    url = captured_url("sec_edgar_full_text_search")
    assert not match("sec_edgar_full_text_search", swap(url, old, new))


def test_edgar_rejects_a_duplicated_parameter() -> None:
    url = captured_url("sec_edgar_full_text_search") + "&forms=10-K"
    assert not match("sec_edgar_full_text_search", url)
