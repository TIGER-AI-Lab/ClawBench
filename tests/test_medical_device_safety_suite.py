"""Offline checks for the isolated medical-device-safety request suite."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from urllib.parse import urlsplit

import pytest
from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[1]
SUITE = ROOT / "test-cases" / "medical-device-safety"
FIXTURES = ROOT / "tests" / "fixtures"
CASES = json.loads(
    (FIXTURES / "medical_device_safety_cases.json").read_text(encoding="utf-8")
)
VALIDATOR = Draft202012Validator(
    json.loads((SUITE.parent / "task.schema.json").read_text(encoding="utf-8"))
)


def task(name: str) -> dict:
    return json.loads((SUITE / name / "task.json").read_text(encoding="utf-8"))


def matches(name: str, url: str, method: str = "GET") -> bool:
    # These tasks have no body or params filters. Mirror the two runtime gates.
    spec = task(name)["eval_schema"]
    return method == spec["method"] and re.search(spec["url_pattern"], url) is not None


def test_inventory() -> None:
    assert len(CASES) == 12
    assert set(CASES) == {d.name for d in SUITE.iterdir() if d.is_dir()}
    others = {
        p.parent.name
        for p in SUITE.parent.glob("*/*/task.json")
        if p.parent.parent != SUITE
    }
    assert others.isdisjoint(CASES)
    assert len({task(n)["instruction"] for n in CASES}) == len(CASES)


@pytest.mark.parametrize("name", sorted(CASES))
def test_schema(name: str) -> None:
    data = task(name)
    VALIDATOR.validate(data)
    assert set(data) == {"instruction", "eval_schema", "time_limit"}
    assert set(data["eval_schema"]) == {"method", "url_pattern"}
    assert data["eval_schema"]["method"] == "GET"
    assert 5 <= data["time_limit"] <= 30


@pytest.mark.parametrize("name", sorted(CASES))
def test_exclusive_matches(name: str) -> None:
    for url in CASES[name]["accept"]:
        parsed = urlsplit(url)
        assert parsed.scheme == "https"
        assert parsed.netloc in {
            "www.accessdata.fda.gov",
            "www.fda.gov",
            "accessgudid.nlm.nih.gov",
            "recalls-rappels.canada.ca",
            "assets.publishing.service.gov.uk",
        }
        assert [n for n in CASES if matches(n, url)] == [name]
        for method in ("POST", "HEAD", "PUT", "DELETE", "PATCH"):
            assert not matches(name, url, method)


@pytest.mark.parametrize("name", sorted(CASES))
def test_near_misses(name: str) -> None:
    case = CASES[name]
    assert case["start"] in case["reject"]
    for url in case["reject"]:
        assert not matches(name, url), url
    for url in case["accept"]:
        parts = urlsplit(url)
        for wrong in (
            url + "0",
            url.replace(parts.netloc, parts.netloc + ".invalid"),
            "https://example.invalid/?next=" + url,
            url + ("&" + parts.query if parts.query else "?id=other"),
        ):
            assert not matches(name, wrong), wrong


def test_interception_evidence() -> None:
    captures = json.loads(
        (FIXTURES / "medical_device_safety_live_captures.json").read_text(
            encoding="utf-8"
        )
    )
    assert captures.keys() == CASES.keys()
    for name, cap in captures.items():
        raw = (SUITE / name / "task.json").read_bytes().replace(b"\r\n", b"\n")
        assert hashlib.sha256(raw).hexdigest() == cap["task_json_sha256"], name
        assert cap["runs_verified"] >= 2
        assert cap["url"] in CASES[name]["accept"]
        assert matches(name, cap["url"], cap["method"])
