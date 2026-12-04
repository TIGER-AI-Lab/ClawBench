"""Source-qualified batch artifacts and resume, without a container or network."""

import argparse
import asyncio
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from clawbench.runner import batch


class FrozenTime(datetime):
    @classmethod
    def now(cls, tz=None):
        return cls(2026, 1, 1, tzinfo=timezone.utc)


def test_builtin_v1_lite_entries_remain_distinct():
    cases = batch.discover_cases(["test-cases/*/002-daily-life-food-doordash"], False)
    assert {case.parent.name for case in cases} == {"v1", "v1-lite"}
    jobs = [batch.Job("model", case, case.name) for case in cases]
    assert len({job.job_id for job in jobs}) == 2


def test_directory_aliases_deduplicate(tmp_path):
    case = tmp_path / "suite" / "case"
    case.mkdir(parents=True)
    (case / "task.json").touch()
    other = tmp_path / "alias"
    try:
        other.symlink_to(case, target_is_directory=True)
    except OSError:
        pytest.skip("directory symlinks unavailable")
    assert batch.discover_cases(
        [str(case), str(other), str(case.parent / "*")], False
    ) == [case.resolve()]


@pytest.fixture
def child_modules():
    # The suite checks that importing batch alone never imports Docker helpers.
    with patch.dict(sys.modules):
        from clawbench.runner import run
        from clawbench.runner.run_support import metadata

        yield run, metadata


def test_batch_child_artifacts_and_resume(monkeypatch, tmp_path, child_modules):
    run, metadata = child_modules

    # Fake jobs never receive process signals, and Windows loops lack handlers.
    def batch_main(args):
        async def main():
            loop = asyncio.get_running_loop()
            with monkeypatch.context() as callbacks:
                callbacks.setattr(loop, "add_signal_handler", lambda *_: None)
                callbacks.setattr(loop, "remove_signal_handler", lambda *_: None)
                return await batch.async_main(args)

        return asyncio.run(main())

    cases = [tmp_path / suite / "same" for suite in ("v1", "v1-lite")]
    for index, case in enumerate(cases):
        case.mkdir(parents=True)
        # Deliberately invalid JSON follows the real child's artifact-writing
        # error path but never reaches container, email or model API calls.
        (case / "task.json").write_text("{" if index == 0 else "[", encoding="utf-8")
    monkeypatch.setattr(batch, "WORKSPACE_ROOT", tmp_path)
    monkeypatch.setattr(batch, "discover_models", lambda *_: ["provider/model"])
    monkeypatch.setattr(batch, "detect_engine", lambda: "fake-engine")
    monkeypatch.setenv("CONTAINER_ENGINE", "fake-engine")
    monkeypatch.setattr(batch, "datetime", FrozenTime)
    monkeypatch.setattr(run, "datetime", FrozenTime)
    monkeypatch.setattr(run, "time", SimpleNamespace(time=lambda: 1767225600))
    monkeypatch.setattr(run, "ensure_workspace_templates", lambda: None)
    monkeypatch.setattr(run, "engine", lambda: "fake-engine")
    monkeypatch.setattr(run, "docker_build", lambda *_: None)
    monkeypatch.setattr(run, "load_model_config", lambda name: {"model": name})
    monkeypatch.setattr(
        run,
        "load_runtime_env",
        lambda: {"PURELY_MAIL_API_KEY": "fake", "PURELY_MAIL_DOMAIN": "example.test"},
    )
    monkeypatch.setattr(metadata, "_runtime_meta", lambda *_: {})

    starts = []

    async def fake_exec(*cmd, **kwargs):
        starts.append(Path(cmd[3]))
        with monkeypatch.context() as child:
            child.setattr(run.sys, "argv", ["clawbench-run", *cmd[3:]])
            with pytest.raises(SystemExit) as exc:
                run.main()

        # Capture now, before another simulated child appends to starts.
        suite = starts[-1].parent.name

        async def communicate():
            return f"fake log for {suite}".encode(), None

        return SimpleNamespace(returncode=exc.value.code, communicate=communicate)

    monkeypatch.setattr(asyncio, "create_subprocess_exec", fake_exec)
    args = argparse.Namespace(
        models=["provider/model"],
        all_models=False,
        cases=[str(c) for c in cases],
        all_cases=False,
        case_range=None,
        cases_dir=tmp_path,
        dry_run=False,
        harness=run.DEFAULT_HARNESS,
        no_judge=True,
        judge=None,
        no_upload=True,
        resume=None,
        output_dir=tmp_path / "out",
        stagger_delay=0,
        job_timeout=None,
    )
    assert batch_main(args) == 1  # fake task_data errors
    base = args.output_dir / "batch-20260101-000000"
    summary = json.loads((base / "batch-summary.json").read_text())
    rows = summary["jobs"]
    assert {row["cases_dir"] for row in rows} == {"v1", "v1-lite"}
    assert {row["case"] for row in rows} == {"same"}
    assert len({row["case_id"] for row in rows}) == 2
    logs = list((base / "batch-logs").glob("*.log"))
    assert {log.read_text() for log in logs} == {
        "fake log for v1",
        "fake log for v1-lite",
    }
    artifacts = {
        meta_path.parent: json.loads(meta_path.read_text())
        for meta_path in (base / "provider--model").glob("*/run-meta.json")
    }
    assert len(artifacts) == 2
    assert (
        len({meta["run_flags"]["container_name"] for meta in artifacts.values()}) == 2
    )
    assert {meta["test_case"] for meta in artifacts.values()} == {"same"}
    for path, meta in artifacts.items():
        job_id = meta["batch_job_id"]
        assert job_id in path.name and job_id in meta["run_flags"]["container_name"]
        assert any(job_id == row["job_id"] for row in rows)
        assert any(job_id in log.name for log in logs)

    next(log for log in logs if log.read_text() == "fake log for v1-lite").unlink()
    starts.clear()
    args.resume = str(base)
    assert batch_main(args) == 1
    assert starts == [cases[1].resolve()]

    # Standalone invocations retain the original layout and metadata fields.
    direct_out = tmp_path / "direct"
    with monkeypatch.context() as child:
        child.setattr(
            run.sys,
            "argv",
            [
                "clawbench-run",
                str(cases[0]),
                "provider/model",
                "--no-judge",
                "--no-build",
                "--no-upload",
                "--output-dir",
                str(direct_out),
            ],
        )
        with pytest.raises(SystemExit) as exc:
            run.main()
    assert exc.value.code == 2
    direct_meta = (
        direct_out
        / "provider--model"
        / f"{run.DEFAULT_HARNESS}-same-provider--model-20260101-000000"
        / "run-meta.json"
    )
    assert "batch_job_id" not in json.loads(direct_meta.read_text())


@pytest.mark.parametrize(
    "evidence", ["exact", "wrong-suite", "missing", "unrelated", "known-collision"]
)
def test_resume_legacy_log_requires_exact_source(monkeypatch, tmp_path, evidence):
    monkeypatch.setattr(batch, "WORKSPACE_ROOT", tmp_path)
    base = tmp_path / "batch"
    log_dir = base / "batch-logs"
    log_dir.mkdir(parents=True)
    run_dir = base / "m" / "h-same-m-20260101-000000"
    run_dir.mkdir(parents=True)
    job = batch.Job("m", tmp_path / "v1-lite" / "same", "same")
    log = log_dir / "same-m.log"
    original = (
        f"INTERCEPTED — results in {run_dir}\n"
        if evidence != "unrelated"
        else "old output\n"
    )
    log.write_text(original, encoding="utf-8")
    if evidence != "missing":
        suite = "v1" if evidence == "wrong-suite" else "v1-lite"
        (run_dir / "run-meta.json").write_text(
            json.dumps(
                {
                    "test_case": "same",
                    "model": "m",
                    "task": {
                        "input_path_kind": "workspace",
                        "input_path": str(Path(suite) / "same"),
                    },
                }
            )
        )
    if evidence == "known-collision":
        row = {"case": "same", "model": "m", "status": "passed"}
        (base / "batch-summary.json").write_text(json.dumps({"jobs": [row, row]}))
    assert batch.apply_resume([job], base) == int(evidence == "exact")
    assert job.status == ("skipped" if evidence == "exact" else "pending")
    assert log.read_text(encoding="utf-8") == original
