"""Offline request checks for the hardware design files proposal."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[1]
SUITE = ROOT / "test-cases" / "hardware-design-files"
FIXTURES = Path(__file__).parent / "fixtures" / "hardware_design_files.json"
CASES = json.loads(FIXTURES.read_text(encoding="utf-8"))
VALIDATE = Draft202012Validator(
    json.loads((SUITE.parent / "task.schema.json").read_text(encoding="utf-8"))
)


def test_hardware_manifest():
    assert {p.parent.name for p in SUITE.glob("*/task.json")} == set(CASES)
    assert len({case["url"] for case in CASES.values()}) == len(CASES) == 12


@pytest.mark.parametrize("slug", sorted(CASES))
def test_hardware_request(slug: str):
    task = json.loads((SUITE / slug / "task.json").read_text(encoding="utf-8"))
    VALIDATE.validate(task)
    expected = CASES[slug]
    schema = task["eval_schema"]
    pattern = re.compile(schema["url_pattern"])

    def matches(method: str, url: str) -> bool:
        # Match the runtime's re.search and request-method check.
        return method == schema["method"] and pattern.search(url) is not None

    url = expected["url"]
    assert expected["start"] in task["instruction"]
    assert url not in task["instruction"]
    assert set(schema) == {"url_pattern", "method"}
    assert expected["method"] == "GET" and matches("GET", url)
    assert not matches("POST", url)
    assert not matches("GET", url + ".bak")
    assert not matches("GET", "https://example.org/?next=" + url)
    assert len(set(expected["near_misses"])) >= 2
    for candidate in [expected["start"], *expected["near_misses"]]:
        assert not matches("GET", candidate), candidate
    for other, case in CASES.items():
        assert matches("GET", case["url"]) == (other == slug)
