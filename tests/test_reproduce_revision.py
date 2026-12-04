import json
import subprocess
import sys
from pathlib import Path

import pytest
from huggingface_hub import HfApi
from huggingface_hub.hf_api import DatasetInfo

from clawbench.eval import reproduce


@pytest.mark.parametrize("requested_revision", [None, "reproduction-tag"])
def test_reproduce_downloads_and_records_resolved_dataset_commit(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    requested_revision: str | None,
) -> None:
    commit = "a" * 40
    model = "minimax-m2.5:free"
    work_dir = tmp_path / "work"
    resolved_refs = []

    def dataset_info(
        _api: HfApi, repo_id: str, *, revision: str, expand: list[str]
    ) -> DatasetInfo:
        assert repo_id == reproduce.REPO_ID
        assert expand == ["sha"]
        resolved_refs.append(revision)
        return DatasetInfo(id=repo_id, sha=commit)

    def run(
        cmd: list[str], *, capture_output: bool, text: bool, check: bool
    ) -> subprocess.CompletedProcess[str]:
        assert capture_output and text and not check
        if cmd[:2] == ["hf", "download"]:
            assert cmd[cmd.index("--revision") + 1] == commit
            destination = Path(cmd[cmd.index("--local-dir") + 1])
            (destination / reproduce.REMOTE_PREFIX / reproduce.slug(model)).mkdir(
                parents=True
            )
        else:
            assert cmd[:3] == [sys.executable, "-m", "clawbench.eval.rescore"]
            batch = Path(cmd[cmd.index("--only-batch") + 1])
            (batch / "rescore-summary.json").write_text(
                json.dumps(
                    {
                        "n_total": 130,
                        "n_intercepted": 3,
                        "reward_pct_lenient": 2 / 130,
                        "reward_pct_strict": 0,
                        "judge_model": "fixture-judge",
                        "rubrics": ["lenient", "strict"],
                    }
                ),
                encoding="utf-8",
            )
        return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")

    argv = [
        "clawbench-reproduce",
        "--model",
        model,
        "--work-dir",
        str(work_dir),
        "--judge-model",
        "fixture-judge",
        "--keep-cache",
    ]
    if requested_revision:
        argv.extend(["--revision", requested_revision])
    monkeypatch.setattr(sys, "argv", argv)
    monkeypatch.setattr(HfApi, "dataset_info", dataset_info)
    monkeypatch.setattr(reproduce.subprocess, "run", run)

    assert reproduce.main() == 0
    assert resolved_refs == [requested_revision or "main"]
    output = capsys.readouterr().out
    assert f"{reproduce.REPO_ID}@{commit}" in output
    assert "fixture-judge (rubric=both)" in output
    [summary_path] = work_dir.rglob("rescore-summary.json")
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    assert summary["trace_dataset"] == {
        "repo_id": reproduce.REPO_ID,
        "revision": commit,
    }
    assert summary["judge_model"] == "fixture-judge"
    assert summary["rubrics"] == ["lenient", "strict"]


def test_reproduce_stops_when_dataset_commit_is_missing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    work_dir = tmp_path / "work"
    monkeypatch.setattr(
        HfApi,
        "dataset_info",
        lambda _api, repo_id, **_kwargs: DatasetInfo(id=repo_id),
    )
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "clawbench-reproduce",
            "--model",
            "minimax-m2.5:free",
            "--work-dir",
            str(work_dir),
        ],
    )

    assert reproduce.main() == 1
    assert "returned no commit" in capsys.readouterr().err
    assert not work_dir.exists()
