"""Offline checks for the Chase benefits research task."""

import json
import re
from pathlib import Path

from jsonschema import Draft202012Validator

from clawbench.runner.judge import _build_user_msg

ROOT = Path(__file__).resolve().parents[1]
TASK_PATH = ROOT / "test-cases/v1/887-finance-investment-card-benefits-chase/task.json"


def test_task_schema_and_unique_v1_id():
    task = json.loads(TASK_PATH.read_text())
    schema = json.loads((ROOT / "test-cases/task.schema.json").read_text())
    Draft202012Validator(schema).validate(task)
    ids = [
        json.loads(path.read_text())["metadata"]["task_id"]
        for path in (ROOT / "test-cases/v1").glob("*/task.json")
    ]
    assert ids.count(task["metadata"]["task_id"]) == 1


def test_submission_interception_is_narrow_and_judge_receives_answer():
    task = json.loads(TASK_PATH.read_text())
    pattern = task["eval_schema"]["url_pattern"]
    assert task["eval_schema"]["method"] == "POST"
    assert re.search(pattern, "http://127.0.0.1:7878/api/task-submit")
    for url in (
        "http://127.0.0.1:7878/submit",
        "http://127.0.0.1:7878/api/task-submit/other",
        "https://creditcards.chase.com/api/task-submit",
        "http://127.0.0.1:7878/api/task-submit.evil.example",
    ):
        assert not re.search(pattern, url)

    answer = "Sample researched benefits and source."
    prompt = _build_user_msg(
        task["instruction"],
        {
            "request": {
                "url": "http://127.0.0.1:7878/api/task-submit",
                "method": "POST",
                "body": {"answer": answer},
            }
        },
        task["judge_context"],
    )
    assert answer in prompt
    assert task["judge_context"]["rubric"] in prompt
    assert "2026-12-05" in prompt
