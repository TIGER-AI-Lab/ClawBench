"""Regression tests for issue #476: temporal anchor for Stage-2 judges and rescore."""

from __future__ import annotations

import json
import re
from datetime import date, timedelta
from pathlib import Path

from clawbench.eval.rescore import rescore_one
from clawbench.runner import judge, judge_llm

CFG = {
    "base_url": "https://j.example/v1",
    "api_key": "k",
    "api_type": "openai-completions",
}


def _next_saturday(anchor: date) -> str:
    days_ahead = (5 - anchor.weekday()) % 7
    if days_ahead == 0:
        days_ahead = 7
    return (anchor + timedelta(days=days_ahead)).isoformat()


def test_judge_request_and_answer_include_run_date_anchor_in_prompt_and_verdict(
    monkeypatch,
) -> None:
    prompts: list[str] = []

    def fake_post(url, headers, payload):
        prompts.append(payload["messages"][1]["content"])
        return {
            "choices": [{"message": {"content": '{"match": true, "reason": "ok"}'}}]
        }

    monkeypatch.setattr(judge, "_post_json", fake_post)

    req_verdict = judge.judge_request(
        CFG,
        "judge-m",
        "Book TaskRabbit for next Saturday 9am-1pm",
        {
            "request": {
                "url": "https://example.test/book",
                "method": "POST",
                "body": {"date": "2026-06-13"},
            }
        },
        run_timestamp="20260610-143000",
        run_timezone="UTC",
    )
    ans_verdict = judge.judge_answer(
        CFG,
        "judge-m",
        "List today's meals",
        "Meals for 2026-06-10",
        run_timestamp="20260610-143000",
        run_timezone="UTC",
    )

    assert len(prompts) == 2
    for prompt in prompts:
        assert "RUN DATE" in prompt
        assert "2026-06-10 (Wednesday)" in prompt
        assert "timezone: UTC" in prompt

    expected_anchor = {
        "date": "2026-06-10",
        "weekday": "Wednesday",
        "timestamp": "2026-06-10T14:30:00Z",
        "timezone": "UTC",
    }
    assert req_verdict["run_date_anchor"] == expected_anchor
    assert "run_date_anchor_missing" not in req_verdict
    assert ans_verdict["run_date_anchor"] == expected_anchor
    assert "run_date_anchor_missing" not in ans_verdict


def test_relative_date_fixture_uses_anchor_not_later_date(monkeypatch) -> None:
    """A Saturday request passes under the run anchor and fails under a later one."""

    def date_aware_post(url, headers, payload):
        user_msg = payload["messages"][1]["content"]
        anchor_m = re.search(r"date:\s*(\d{4}-\d{2}-\d{2})", user_msg)
        req_m = re.search(r'"date":\s*"(\d{4}-\d{2}-\d{2})"', user_msg)
        assert anchor_m and req_m
        expected_sat = _next_saturday(date.fromisoformat(anchor_m.group(1)))
        matched = req_m.group(1) == expected_sat
        return {
            "choices": [
                {
                    "message": {
                        "content": json.dumps(
                            {
                                "match": matched,
                                "reason": (
                                    f"expected {expected_sat}, got {req_m.group(1)}"
                                ),
                            }
                        )
                    }
                }
            ]
        }

    monkeypatch.setattr(judge, "_post_json", date_aware_post)
    monkeypatch.setattr(judge_llm, "_post_json", date_aware_post)

    intercept = {
        "request": {
            "url": "https://taskrabbit.test/book",
            "method": "POST",
            "body": {"date": "2026-06-13", "slot": "9am-1pm"},
        }
    }
    instruction = "Book a Tasker for next Saturday 9am-1pm."

    # Run on Wednesday 2026-06-10 -> next Saturday is 2026-06-13 -> match
    v_run = judge.judge_request(
        CFG, "m", instruction, intercept, run_timestamp="20260610-090000"
    )
    assert v_run["match"] is True
    assert v_run["run_date_anchor"]["date"] == "2026-06-10"

    # Later anchor (2026-06-17) -> next Saturday is 2026-06-20 -> mismatch
    v_later = judge.judge_request(
        CFG, "m", instruction, intercept, run_timestamp="20260617-090000"
    )
    assert v_later["match"] is False
    assert v_later["run_date_anchor"]["date"] == "2026-06-17"

    # Lenient judge honors the same anchor
    v_lenient = judge_llm.judge_request(
        CFG, "m", instruction, intercept, run_timestamp="20260610-090000"
    )
    assert v_lenient["match"] is True
    assert v_lenient["run_date_anchor"]["date"] == "2026-06-10"


def test_rescore_reads_anchor_from_run_meta_and_records_in_verdict(
    tmp_path: Path, monkeypatch
) -> None:
    run_dir = tmp_path / "model-a" / "run-1"
    (run_dir / "data").mkdir(parents=True)
    (run_dir / "run-meta.json").write_text(
        json.dumps(
            {
                "intercepted": True,
                "instruction": "Book for next Saturday",
                "timestamp": "20260610-090000",
            }
        ),
        encoding="utf-8",
    )
    (run_dir / "data" / "interception.json").write_text(
        json.dumps(
            {"request": {"url": "https://example.test", "body": {"date": "2026-06-13"}}}
        ),
        encoding="utf-8",
    )

    seen_prompts: list[str] = []

    def fake_post(url, headers, payload):
        seen_prompts.append(payload["messages"][1]["content"])
        return {
            "choices": [{"message": {"content": '{"match": true, "reason": "ok"}'}}]
        }

    monkeypatch.setattr(judge, "_post_json", fake_post)
    monkeypatch.setattr(judge_llm, "_post_json", fake_post)

    out = rescore_one(
        model_cfg=CFG,
        judge_model="judge-a",
        run_dir=run_dir,
        force=True,
        rubrics=["strict", "lenient"],
        judge_funcs={"strict": judge.judge_request, "lenient": judge_llm.judge_request},
    )

    assert len(seen_prompts) == 2
    for p in seen_prompts:
        assert "2026-06-10 (Wednesday)" in p

    for rubric, filename in (("strict", "judge.json"), ("lenient", "judge_llm.json")):
        assert out[rubric]["run_date_anchor"]["date"] == "2026-06-10"
        saved = json.loads((run_dir / filename).read_text(encoding="utf-8"))
        assert saved["run_date_anchor"]["date"] == "2026-06-10"
        assert "run_date_anchor_missing" not in saved


def test_rescore_marks_missing_anchor_without_falling_back_to_today(
    tmp_path: Path, monkeypatch
) -> None:
    run_dir = tmp_path / "model-a" / "run-no-ts"
    (run_dir / "data").mkdir(parents=True)
    (run_dir / "run-meta.json").write_text(
        json.dumps({"intercepted": True, "instruction": "Book for tomorrow"}),
        encoding="utf-8",
    )
    (run_dir / "data" / "interception.json").write_text(
        json.dumps({"request": {"url": "https://example.test"}}),
        encoding="utf-8",
    )

    seen_prompts: list[str] = []

    def fake_post(url, headers, payload):
        seen_prompts.append(payload["messages"][1]["content"])
        return {
            "choices": [{"message": {"content": '{"match": true, "reason": "ok"}'}}]
        }

    monkeypatch.setattr(judge, "_post_json", fake_post)

    out = rescore_one(
        model_cfg=CFG,
        judge_model="judge-a",
        run_dir=run_dir,
        force=True,
        rubrics=["strict"],
        judge_funcs={"strict": judge.judge_request},
    )

    assert "RUN DATE" not in seen_prompts[0]
    assert out["strict"]["run_date_anchor"] is None
    assert out["strict"]["run_date_anchor_missing"] is True
    saved = json.loads((run_dir / "judge.json").read_text(encoding="utf-8"))
    assert saved["run_date_anchor"] is None
    assert saved["run_date_anchor_missing"] is True
