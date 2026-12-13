"""Windows-safe Ctrl+C handling for the batch runner."""

from __future__ import annotations

import argparse
import asyncio
import signal
import sys
import types
from pathlib import Path
from typing import Any, cast

import pytest

from clawbench.runner import batch


class _FakeLoop:
    def __init__(self, supports_loop_handlers: bool) -> None:
        self.supports_loop_handlers = supports_loop_handlers
        self.added: list[tuple[int, Any]] = []
        self.removed: list[int] = []
        self.scheduled: list[Any] = []

    def add_signal_handler(self, sig: int, callback: Any) -> None:
        if not self.supports_loop_handlers:
            raise NotImplementedError
        self.added.append((sig, callback))

    def remove_signal_handler(self, sig: int) -> bool:
        self.removed.append(sig)
        return True

    def call_soon_threadsafe(self, callback: Any) -> None:
        self.scheduled.append(callback)


def _as_loop(loop: _FakeLoop) -> asyncio.AbstractEventLoop:
    return cast(asyncio.AbstractEventLoop, loop)


def test_stop_handlers_prefer_the_event_loop(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    loop = _FakeLoop(supports_loop_handlers=True)
    fallback_calls: list[tuple[Any, ...]] = []
    monkeypatch.setattr(
        batch.signal, "signal", lambda *args: fallback_calls.append(args)
    )

    restore = batch._install_stop_handlers(_as_loop(loop), lambda: None)
    restore()

    assert [sig for sig, _ in loop.added] == [signal.SIGINT, signal.SIGTERM]
    assert loop.removed == [signal.SIGINT, signal.SIGTERM]
    assert fallback_calls == []


def test_stop_handlers_fall_back_to_the_signal_module(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    loop = _FakeLoop(supports_loop_handlers=False)
    installed: dict[int, Any] = {}

    monkeypatch.setattr(batch.signal, "getsignal", lambda sig: ("previous", sig))

    def fake_signal(sig: int, handler: Any) -> Any:
        installed[sig] = handler
        return ("previous", sig)

    monkeypatch.setattr(batch.signal, "signal", fake_signal)

    calls: list[str] = []
    restore = batch._install_stop_handlers(
        _as_loop(loop), lambda: calls.append("signal")
    )

    assert set(installed) == {signal.SIGINT, signal.SIGTERM}
    installed[signal.SIGINT](signal.SIGINT, None)
    assert len(loop.scheduled) == 1
    loop.scheduled[0]()
    assert calls == ["signal"]

    restore()
    assert installed[signal.SIGINT] == ("previous", signal.SIGINT)
    assert installed[signal.SIGTERM] == ("previous", signal.SIGTERM)


def test_signal_process_group_terminates_then_kills_on_windows(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class _Proc:
        pid = 4242

        def __init__(self) -> None:
            self.events: list[str] = []

        def terminate(self) -> None:
            self.events.append("terminate")

        def kill(self) -> None:
            self.events.append("kill")

    monkeypatch.setattr(batch, "_IS_WINDOWS", True)
    proc = _Proc()

    batch._signal_process_group(cast(Any, proc), force=False)
    batch._signal_process_group(cast(Any, proc), force=True)

    assert proc.events == ["terminate", "kill"]


_POSIX_SIGKILL = getattr(signal, "SIGKILL", None)


@pytest.mark.skipif(_POSIX_SIGKILL is None, reason="POSIX-only process groups")
def test_signal_process_group_uses_killpg_on_posix(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[tuple[int, int]] = []
    monkeypatch.setattr(batch, "_IS_WINDOWS", False)
    monkeypatch.setattr(
        batch.os,
        "killpg",
        lambda pid, sig: calls.append((pid, sig)),
        raising=False,
    )

    class _Proc:
        pid = 4242

    proc = cast(Any, _Proc())
    batch._signal_process_group(proc, force=False)
    batch._signal_process_group(proc, force=True)

    assert calls == [(4242, signal.SIGTERM), (4242, _POSIX_SIGKILL)]


def _batch_args(output_dir: Path) -> argparse.Namespace:
    return argparse.Namespace(
        models=["model-a"],
        all_models=False,
        cases=["case"],
        all_cases=False,
        case_range=None,
        cases_dir="test-cases",
        dry_run=False,
        output_dir=str(output_dir),
        max_concurrent=2,
        stagger_delay=0,
        resume=None,
        no_upload=True,
        harness="openclaw",
        browser_runtime="local",
        browser_cdp_url=None,
        browser_runtime_options=None,
        judge="judge-model",
        no_judge=True,
        job_timeout=None,
    )


def test_batch_reaches_job_startup_without_loop_signal_support(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    case_dir = tmp_path / "001-example"
    case_dir.mkdir()
    (case_dir / "task.json").write_text('{"time_limit": 1}')

    monkeypatch.setattr(batch, "discover_models", lambda *args: ["model-a"])
    monkeypatch.setattr(batch, "discover_cases", lambda *args, **kwargs: [case_dir])
    monkeypatch.setattr(batch, "detect_engine", lambda: "docker")

    run_module = types.ModuleType("clawbench.runner.run")
    setattr(run_module, "docker_build", lambda harness: None)
    monkeypatch.setitem(sys.modules, "clawbench.runner.run", run_module)

    started: list[str] = []

    async def fake_run_job(job: batch.Job, *args: Any, **kwargs: Any) -> None:
        started.append(job.case_name)
        job.status = "passed"

    monkeypatch.setattr(batch, "run_job", fake_run_job)

    installed: dict[int, Any] = {}

    def fake_signal(sig: int, handler: Any) -> Any:
        installed[sig] = handler
        return signal.SIG_DFL

    monkeypatch.setattr(batch.signal, "getsignal", lambda sig: signal.SIG_DFL)
    monkeypatch.setattr(batch.signal, "signal", fake_signal)

    async def scenario() -> int:
        loop = asyncio.get_running_loop()

        def unsupported(*args: Any) -> None:
            raise NotImplementedError

        monkeypatch.setattr(loop, "add_signal_handler", unsupported)
        return await batch.async_main(_batch_args(tmp_path))

    rc = asyncio.run(scenario())

    assert rc == 0
    assert started == [case_dir.name]
    assert set(installed) == {signal.SIGINT, signal.SIGTERM}
