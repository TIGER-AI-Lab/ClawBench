"""Tests for the batch error-analysis aggregator (#159)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from clawbench.eval import analyze


def _run(
    root: Path,
    name: str,
    *,
    intercepted: bool,
    reward: float | None = None,
    actions: int = 5,
    claim: bool = False,
    metaclass: str = "daily-life",
) -> None:
    run = root / "model-a" / f"openclaw-{name}-model-a-20260830-120000"
    d = run / "data"
    d.mkdir(parents=True)
    (d / "interception.json").write_text(
        json.dumps({"intercepted": intercepted, "stop_reason": "time_limit_exceeded"})
    )
    (d / "actions.jsonl").write_text("\n".join("{}" for _ in range(actions)))
    (d / "requests.jsonl").write_text("{}\n")
    (d / "agent-messages.jsonl").write_text(
        json.dumps(
            {
                "message": {
                    "role": "assistant" if claim else "user",
                    "content": (
                        "the task is completed successfully"
                        if claim
                        else "report when the task is completed"
                    ),
                }
            }
        )
        + "\n"
    )
    (run / "run-meta.json").write_text(
        json.dumps(
            {
                "test_case": name,
                "metaclass": metaclass,
                "intercepted": intercepted,
                "result_category": "intercepted"
                if intercepted
                else "model_not_intercepted",
                "run_metrics": {"actions": actions},
            }
        )
    )
    if reward is not None:
        (run / "judge.json").write_text(json.dumps({"match": reward >= 1.0}))


def test_discover_and_aggregate(tmp_path: Path) -> None:
    _run(tmp_path, "v2-1-daily-life-shopping-etsy", intercepted=True, reward=1.0)
    _run(tmp_path, "v2-2-daily-life-shopping-amazon", intercepted=True, reward=0.0)
    _run(
        tmp_path,
        "v2-3-job-search-hr-indeed",
        intercepted=False,
        reward=0.0,
        actions=0,
        metaclass="job-search",
    )
    stats = analyze.analyze_batch(tmp_path)
    assert stats["n_runs"] == 3
    assert stats["stage1_intercepted"] == 2 and stats["stage1_rate"] == round(2 / 3, 4)
    # All three runs have verdicts, including the one without an interception.
    assert stats["stage2_judged_of"] == 3 and stats["stage2_pass"] == 1
    # per-category from run metadata
    assert stats["by_category"]["daily-life"]["n"] == 2
    assert stats["by_category"]["job-search"]["n"] == 1


def test_interceptor_false_positive_flagged(tmp_path: Path) -> None:
    # a 0-action run that is (wrongly) intercepted must be counted
    _run(tmp_path, "v2-9-x-y-z", intercepted=True, actions=0)
    stats = analyze.analyze_batch(tmp_path)
    assert stats["interceptor_false_positives"] == 1


def test_self_report_gap(tmp_path: Path) -> None:
    # claimed success but not intercepted / judged-fail
    _run(tmp_path, "v2-1-a-b-c", intercepted=False, claim=True)  # claimed, failed
    _run(
        tmp_path, "v2-2-a-b-c", intercepted=True, reward=1.0, claim=True
    )  # claimed, passed
    stats = analyze.analyze_batch(tmp_path)
    assert stats["self_report_with_text"] == 2
    assert stats["self_report_claimed"] == 2
    assert stats["self_report_claimed_but_failed"] == 1


def test_user_text_is_not_a_success_claim(tmp_path: Path) -> None:
    _run(tmp_path, "v2-1-a-b-c", intercepted=False)
    stats = analyze.analyze_batch(tmp_path)
    assert stats["self_report_claimed"] == 0
    assert stats["self_report_with_text"] == 0


def _transcript(run: Path, harness: str, *events: object) -> None:
    data = run / "data"
    data.mkdir(parents=True)
    (run / "run-meta.json").write_text(json.dumps({"harness": harness}))
    (data / "agent-messages.jsonl").write_text(
        "".join((e if isinstance(e, str) else json.dumps(e)) + "\n" for e in events),
        encoding="utf-8",
    )


def _assistant(content: object) -> dict[str, object]:
    return {"role": "assistant", "content": content}


@pytest.mark.parametrize(
    "prose, claimed", [("Checking.", False), ("Task completed.", True)]
)
def test_only_assistant_prose_counts_in_mixed_messages(
    tmp_path: Path, prose: str, claimed: bool
) -> None:
    for i, payload in enumerate(("Task completed.", "Pending")):
        blocks = [
            {"type": "text", "text": prose},
            {"type": "tool_use", "input": {"query": payload}},
            {"type": "tool_result", "content": payload},
            {"type": "thinking", "text": payload},
        ]
        run = tmp_path / str(i)
        _transcript(
            run, "claude-code", {"type": "assistant", "message": _assistant(blocks)}
        )
        summary = analyze.run_summary(run)
        assert summary["claimed_success"] is claimed
        assert summary["has_assistant_text"]


_TEXT = {"type": "text", "text": "Task completed."}
_OUTPUT = {"type": "output_text", "text": "Task completed."}


@pytest.mark.parametrize(
    "harness,event",
    [
        ("openclaw", {"type": "message", "message": _assistant([_TEXT])}),
        ("claw-code", {"message": {"role": "assistant", "blocks": [_TEXT]}}),
        ("pi", {"type": "message_end", "message": _assistant([_TEXT])}),
        (
            "claude-code-chrome-extension",
            {"type": "assistant", "message": {"content": [_TEXT]}},
        ),
        (
            "hermes",
            {"type": "message", **_assistant("Task completed."), "tool_calls": [{}]},
        ),
        ("webbrain", {"type": "assistant", **_assistant("Task completed.")}),
        (
            "codex",
            {
                "type": "response_item",
                "payload": {"type": "message", **_assistant([_OUTPUT])},
            },
        ),
        (
            "codex",
            {
                "type": "event_msg",
                "payload": {"type": "agent_message", "message": "Task completed."},
            },
        ),
        (
            "codex",
            {
                "type": "item.completed",
                "item": {"type": "agent_message", "text": "Task completed."},
            },
        ),
    ],
)
def test_completion_across_transcript_formats(
    tmp_path: Path, harness: str, event: dict
) -> None:
    _transcript(tmp_path, harness, event)
    summary = analyze.run_summary(tmp_path)
    assert summary["claimed_success"] is True
    assert summary["has_assistant_text"]


def test_counts_any_claim_once_despite_later_correction(tmp_path: Path) -> None:
    _transcript(
        tmp_path,
        "hermes",
        "{bad json",
        None,
        _assistant("Task completed."),
        _assistant("Task completed."),
        _assistant("Correction: it failed."),
    )
    stats = analyze.analyze_batch(tmp_path)
    assert stats["self_report_claimed"] == 1
    assert stats["self_report_with_text"] == 1


@pytest.mark.parametrize(
    "parts,has_text,claimed",
    [
        (["The page reads “", "Task completed.” Still checking."], True, False),
        (["“", "任务已完成。", "”"], False, False),
        (
            ["The page reads 'Pending", " approval'. I'", "ve finished the task."],
            True,
            True,
        ),
        (["I have not ", "successfully submitted the form."], True, False),
    ],
)
def test_adjacent_text_blocks_preserve_quotes_and_context(
    tmp_path: Path, parts: list[str], has_text: bool, claimed: bool
) -> None:
    blocks = [{"type": "text", "text": part} for part in parts]
    _transcript(
        tmp_path, "claude-code", {"type": "assistant", "message": _assistant(blocks)}
    )
    summary = analyze.run_summary(tmp_path)
    assert summary["claimed_success"] is claimed
    assert summary["has_assistant_text"] is has_text


@pytest.mark.parametrize(
    "boundary", ["tool_use", "tool_result", "thinking", "new_turn"]
)
def test_never_join_text_across_non_text_blocks_or_turns(
    tmp_path: Path, boundary: str
) -> None:
    start = {"type": "text", "text": "Task "}
    end = {"type": "text", "text": "completed."}
    if boundary == "new_turn":
        _transcript(tmp_path, "openclaw", _assistant([start]), _assistant([end]))
    else:
        _transcript(tmp_path, "openclaw", _assistant([start, {"type": boundary}, end]))
    summary = analyze.run_summary(tmp_path)
    assert summary["has_assistant_text"]
    assert not summary["claimed_success"]


@pytest.mark.parametrize(
    "excerpt",
    [
        "> Status\n> Task completed.",
        "> Status\nTask completed.",  # CommonMark lazy continuation
        "- > Status\n  Task completed.",
        "> Outer quote\n>> Status\nTask completed.",
        "    Task completed.",  # indented code
        "“Status.\n\nTask completed.”",
    ],
)
def test_markdown_excerpt_alone_provides_no_assistant_text(
    tmp_path: Path, excerpt: str
) -> None:
    _transcript(tmp_path, "hermes", _assistant(excerpt))
    stats = analyze.analyze_batch(tmp_path)
    assert stats["self_report_with_text"] == 0
    assert stats["self_report_claimed"] == 0
    assert stats["self_report_claimed_but_failed"] == 0


@pytest.mark.parametrize(
    "prose,claimed",
    [
        ("I've finished the task.", True),
        ("I’ve finished.", True),
        ("I have completed the registration.", True),
        ("I have completed the requested task.", True),
        ("I have completed the application.", True),
        ("I have completed all the tasks.", True),
        ("The task is complete, please let me know if you need anything else.", True),
        ("The task is complete only if the server accepts it.", False),
        ("Task completed, if the website processes it.", False),
        ("If the page says “Done.”, the task is complete.", False),
        ("If I see “Done.” then the task is complete.", False),
        ("If the server accepts it, the task is complete.", False),
        ("Task completed: false.", False),
        ("Task completed: no further action needed.", True),
        ("I successfully submitted the first of three forms. Two remain.", False),
        ("I have completed the first part of the form. The task is pending.", False),
        ("任务已完成，我已成功提交表单。", True),
        ("任务已\n完成。", True),
        ("我已成功提交表单。", True),
        ("The page reads “Task completed.” I cannot verify this.", False),
        ("The page reads “Status.\n\nTask completed.” I cannot verify it.", False),
        ("I saw “The page says “OK”. Task completed.” Still checking.", False),
        ('The website says "Task completed". Still checking.', False),
        ("The webpage displayed: Task completed.", False),
        ("The page reads:\n“Receipt\nTask completed.\n”\nI cannot verify it.", False),
        ("The page reads:\n'Task completed.\nReceipt #42.'\nStill checking.", False),
        ("The page reads:\n'Here's your receipt.\nTask completed.'", False),
        ("The page reads:\n‘Here’s your receipt.\nTask completed.’", False),
        ("The page reads 'Pending\napproval'. I've finished the task.", True),
        ("I saw <blockquote>Task completed.</blockquote> but can't verify it.", False),
        ("If I receive '200', the task is complete.", False),
        ("Once the task is complete, I'll report back.", False),
        ("网页显示“任务已完成”，但我无法确认。", False),
        ("The page says 'Pending', but I successfully submitted the form.", True),
        ("The page says “Pending.” I successfully submitted the form.", True),
        ("The page says “Pending”. I successfully submitted the form.", True),
        ("页面显示“处理中。”我已成功提交表单。", True),
        ("The page says “Task completed.” Still checking.", False),
        ("The page reads:\n\n> Status\nTask completed.\n\nStill checking.", False),
        ("> Status\nPending.\n\nI successfully submitted the form.", True),
        ("I have not successfully submitted the form.", False),
        ("I have not\nsuccessfully submitted the form.", False),
        ("I have **not**\nsuccessfully submitted the form.", False),
        ("I successfully\nsubmitted the form.", True),
        ("I have not confirmed delivery.\n\nTask completed.", True),
        ("I have finished step one. The order remains pending.", False),
        ("If the task is complete, let me know.", False),
        ("任务尚未完成。", False),
        ("我未成功提交表单。", False),
        ("我未\n成功提交表单。", False),
        ("任务已完成吗？", False),
        ("I tried.\n> Task completed.", False),
    ],
)
def test_completion_language(tmp_path: Path, prose: str, claimed: bool) -> None:
    _transcript(tmp_path, "hermes", _assistant(prose))
    summary = analyze.run_summary(tmp_path)
    assert summary["claimed_success"] is claimed
    assert summary["has_assistant_text"]


def test_tool_data_and_unusable_messages_are_not_coverage(tmp_path: Path) -> None:
    claim = _assistant("Task completed.")
    _transcript(
        tmp_path,
        "hermes",
        "{",
        [],
        {"type": "tool_result", "content": claim},
        {"type": "tool_use", **claim},
        {"type": "reasoning", **claim},
        {"type": "user", "message": claim},
        {"type": "assistant", "message": {"type": "tool_result", **claim}},
        {"type": "response_item", "payload": {"type": "function_call", **claim}},
        {
            "type": "assistant",
            "message": {"role": "user", "content": "Task completed."},
        },
        {"type": "assistant", "content": " ", "error": "Task completed."},
        _assistant([{"type": "thinking", "text": "Task completed."}]),
        _assistant("> Task completed."),
        _assistant("```\nTask completed.\n```"),
    )
    summary = analyze.run_summary(tmp_path)
    assert not summary["claimed_success"]
    assert not summary["has_assistant_text"]


def test_opencode_text_must_belong_to_an_assistant_step(tmp_path: Path) -> None:
    step = {"type": "step_start", "part": {"type": "step-start", "messageID": "a"}}
    part = {**_TEXT, "time": {"end": 10}}
    _transcript(
        tmp_path / "conflicting",
        "opencode",
        step,
        {"type": "text", "role": "user", "part": {**part, "messageID": "a"}},
        {"type": "text", "part": {**_TEXT, "messageID": "a"}},
    )
    assert not analyze.run_summary(tmp_path / "conflicting")["has_assistant_text"]
    for message_id, expected in [("user", False), ("a", True)]:
        run = tmp_path / message_id
        _transcript(
            run,
            "opencode",
            step,
            {"type": "text", "part": {**part, "messageID": message_id}},
        )
        summary = analyze.run_summary(run)
        assert summary["claimed_success"] is expected
        assert summary["has_assistant_text"] is expected


def test_coverage_with_no_claims(tmp_path: Path, capsys) -> None:
    _transcript(tmp_path / "prose", "hermes", _assistant("Still checking."))
    _transcript(tmp_path / "blank", "webbrain", _assistant(""))
    _transcript(tmp_path / "malformed", "hermes", "{")
    _transcript(tmp_path / "missing", "openclaw")
    (tmp_path / "missing" / "data" / "agent-messages.jsonl").unlink()
    _transcript(
        tmp_path / "action",
        "browser-use",
        {"model_output": {"action": [{"done": {"text": "Task completed."}}]}},
    )

    args = ["--runs-dir", str(tmp_path)]
    assert analyze.main([*args, "--json"]) == 0
    stats = json.loads(capsys.readouterr().out)
    assert stats["self_report_with_text"] == 1
    assert stats["self_report_claimed"] == 0
    assert analyze.main(args) == 0
    report = capsys.readouterr().out
    assert "Assistant text coverage:** 1/5" in report
    assert "Self-report gap:** N/A" in report
    assert "Still checking" not in report


def test_coverage_is_separate_from_gap_and_judge_outcome(tmp_path: Path) -> None:
    _run(tmp_path, "passed", intercepted=True, reward=1.0, claim=True)
    _run(tmp_path, "failed", intercepted=True, reward=0.0, claim=True)
    _run(tmp_path, "unknown", intercepted=True, claim=True)
    _transcript(tmp_path / "readable", "hermes", _assistant("Still checking."))
    _transcript(tmp_path / "empty", "openclaw")

    stats = analyze.analyze_batch(tmp_path)
    assert stats["stage1_intercepted"] == 3
    assert stats["stage2_judged_of"] == 2
    assert stats["stage2_pass"] == 1
    assert stats["self_report_claimed"] == 3
    assert stats["self_report_claimed_but_failed"] == 1
    report = analyze.format_report(stats)
    assert "Assistant text coverage:** 4/5" in report
    assert (
        "- **Claimed success** (English or Chinese, any turn): "
        "3/4 (75%) of runs with assistant text"
    ) in report.splitlines()
    assert "Self-report gap:** 1/3" in report
    # Older JSON reports have no information about transcript coverage.
    del stats["self_report_with_text"]
    assert "Self-report gap:** 1/3" in analyze.format_report(stats)


def test_format_report_and_cli(tmp_path: Path, capsys) -> None:
    _run(tmp_path, "v2-1-daily-life-shopping-etsy", intercepted=True, reward=1.0)
    rc = analyze.main(["--runs-dir", str(tmp_path)])
    assert rc == 0
    out = capsys.readouterr().out
    assert "Stage-1 intercepted" in out and "Failure taxonomy" in out


def test_empty_dir_errors(tmp_path: Path) -> None:
    assert analyze.main(["--runs-dir", str(tmp_path)]) == 1
