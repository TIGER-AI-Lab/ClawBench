# Legal research

Twelve tasks in which the agent retrieves a specific legal or regulatory source:

- a regulation as it stood on a date;
- a comparison of two versions;
- an official annual edition;
- a public law or a bill version;
- a printed Federal Register rule;
- a statute's consolidation in force on a given day;
- a Supreme Court docket;
- a filtered case law search;
- a filtered search of SEC filings.

They run on seven public sources:

- eCFR;
- GovInfo;
- the Federal Register;
- Ontario e-Laws;
- the Supreme Court of the United States;
- CourtListener;
- SEC EDGAR full-text search.

No account, payment or CAPTCHA is involved. Released V1/V2 and framework code are unchanged.

Legal research is mostly about getting the *version* right, and the existing corpora do not test it. Every source here puts the requested document next to near misses that look almost the same:

- **Point in time.** Examples are the January 1, 2019 text of 21 CFR 101.9 rather than the current one, and the Residential Tenancies Act consolidation that starts on January 1, 2018 rather than the one that ends the day before.
- **Document stage.** Examples are a bill as introduced rather than engrossed or enrolled, a public law rather than its enrolled bill, a final rule rather than the proposed rule, and the printed Federal Register rather than the public inspection copy.
- **Edition.** The official 2020 annual CFR edition rather than the eCFR.
- **Filters.** For example, Supreme Court opinions only, an exact phrase, a filing date range and newest first. Or Form 8-K only, over a custom date range.

The evaluated outcome is the request that opens or downloads the right document, or runs the correctly filtered search. Every request is a read, so a wrong one is harmless and the matchers can be strict.

## Tasks

| Task | Source | Request intercepted | What it tests |
| --- | --- | --- | --- |
| `ecfr_section_point_in_time` | eCFR | `GET /on/2019-01-01/.../section-101.9` | Go to Date; section, not whole part |
| `ecfr_compare_two_dates` | eCFR | `GET /compare/2024-12-31/to/2024-01-01/.../section-1910.1200` | Compare Dates; either order accepted |
| `govinfo_cfr_annual_edition_part_pdf` | GovInfo | `GET .../CFR-2020-title21-vol2-part101.pdf` | Annual edition, volume, part |
| `govinfo_public_law_pdf` | GovInfo | `GET .../PLAW-117publ167.pdf` | Public law, not enrolled bill or Statutes at Large |
| `govinfo_bill_as_introduced_pdf` | GovInfo | `GET .../BILLS-117hr3684ih.pdf` | Introduced version, not `eh`, `eas` or `enr` |
| `federal_register_printed_rule_pdf` | Federal Register | `GET govinfo.gov/.../FR-2024-04-26/pdf/2024-07773.pdf` | Printed final rule, not public inspection or the proposed rule |
| `federal_register_filtered_search` | Federal Register | `GET /documents/search?...` | Term, agency, Rule type only, year 2023 |
| `ontario_elaws_statute_point_in_time` | Ontario e-Laws | `GET /laws/statute/90m56/v26` | Consolidation in force on a date |
| `ontario_elaws_version_period_boundary` | Ontario e-Laws | `GET /laws/statute/06r17/v31` | A date on a consolidation boundary (`v30` ends the day before) |
| `supreme_court_docket_by_number` | Supreme Court | `GET /search.aspx?filename=/docket/.../22-451.html` | Docket search; companion case 22-1219 excluded |
| `courtlistener_supreme_court_opinion_search` | CourtListener | `GET /?q=...&type=o&court=scotus&...` | Exact phrase, court, date range, sort |
| `sec_edgar_full_text_search` | SEC EDGAR | `GET efts.sec.gov/LATEST/search-index?...` | Exact phrase, Form 8-K, custom range |

## How the requests are matched

- **Fixed paths** (eCFR, GovInfo, the printed Federal Register, e-Laws, the Supreme Court docket) are anchored on the full path.
  - A trailing query or fragment is allowed, and eCFR accepts the optional hierarchy segments, because the site redirects between those forms.
  - e-Laws is a single-page app. The pattern accepts the page URL, which is what an agent typing the address sends, and the `doc-search` API call, which is what clicking a version sends.
- **Searches** (Federal Register, CourtListener, EDGAR) require every constrained parameter, in any order.
  - Brackets and dates are accepted raw or percent-encoded, and spaces as `+` or `%20`.
  - EDGAR and CourtListener reject a duplicated parameter.
  - The Federal Register form always submits empty placeholder values. Those are allowed, but any other document type or agency is rejected, so ticking Proposed Rule as well fails.

## Validation

**Live interception: 12/12.** Each task was run with `clawbench-run <task> --human` in the base runtime image. The site's own UI was then operated over CDP inside the container, as an agent would: navigating, filling fields, clicking links and buttons. Every run ended with the interceptor blocking the task's request and `run-meta.json` recording `intercepted: true`. The captured requests are in `tests/fixtures/legal_research_live_captures.json`, with the SHA-256 of each `interception.json`.

One run is a useful negative. The first scripted EDGAR attempt typed the filing type without the form registering it, so the search went out without `forms=8-K`. The pattern correctly did not count it. It was then rerun with key events, and the rerun intercepted.

**Offline checks: 121** (`tests/test_legal_research_suite.py`):
- schema and runner validation;
- each live capture matches its own task and no other task;
- equivalent encodings and paths are accepted;
- near misses are rejected:
  - other dates and versions, including the version that ends the day before;
  - sibling documents (enrolled, engrossed and Senate amendment bill versions, the public law of a different act, the proposed rule, the public inspection PDF, other CFR years, the whole volume);
  - each search filter dropped or changed;
  - relevance ordering;
  - the unquoted phrase;
  - an added document type;
  - the wrong HTTP method.
- A mutation check also passed: dropping the sort, the form type or the version from a pattern makes the suite fail.

**Verification environment.** Same as #393: the shipped PurelyMail key is revoked ([#384](https://github.com/TIGER-AI-Lab/ClawBench/issues/384)), so mailbox creation was skipped, and the runtime scripts were normalised to LF to build on Windows. Neither change is part of this PR. No model ran, and the Stage 2 judge was not exercised.

**Sources considered and dropped.**
- legislation.gov.uk loads, but for the container's browser its CDN served a days-old cached 404 for some Acts, so a task there would fail for reasons the agent cannot control.
- Congress.gov and Justice Laws (Canada) show a browser challenge.
- uscode.house.gov returned not-found pages inside the container.

## Limits

- Sites change. A changed URL shows up as a task that no longer intercepts, and the fixtures make the expected request explicit for whoever updates it.
- e-Laws version numbers are stable for past consolidations, but new versions are added at the top. The tasks ask for past dates only.
- Search results change over time; the tasks score the request, not the results.

## Running

```bash
uv run clawbench-batch --models <model> --cases-dir test-cases/legal-research --all-cases
uv run clawbench-run test-cases/legal-research/ontario_elaws_version_period_boundary --human
```
