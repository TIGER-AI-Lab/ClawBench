"""ClawBench batch test driver — run model x case cross-product concurrently."""

import argparse
import asyncio
import fnmatch
import hashlib
import itertools
import json
import os
import re
import signal
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Protocol

import yaml

from clawbench.runner.run_support.config import engine
from clawbench.utils.paths import ASSET_ROOT, WORKSPACE_ROOT, ensure_workspace_templates
from clawbench.utils.timeouts import (
    BATCH_JOB_GRACE_S,
    DEFAULT_TIME_LIMIT_S,
    JOB_KILL_GRACE_S,
)


# Re-exported under its historical name. The body used to be a third copy of
# the same PATH probe; it is config.engine() now that importing config no
# longer costs a container-engine probe.
detect_engine = engine


# ---------------------------------------------------------------------------
# Discovery
# ---------------------------------------------------------------------------

MODELS_YAML = WORKSPACE_ROOT / "models" / "models.yaml"
CASE_SUITES = {
    "v1": "test-cases/v1",
    "v2": "test-cases/v2",
    "v1-lite": "test-cases/v1-lite",
    "claw-eval": "test-cases/claw-eval",
}
DEFAULT_CASES_SUITE = "v2"
MANAGED_BROWSER_RUNTIMES = frozenset({"browserbase", "kernel"})


def load_models_yaml() -> dict:
    """Load all model definitions from models/models.yaml."""
    if not MODELS_YAML.exists():
        print(
            f"ERROR: {MODELS_YAML} not found (copy models.example.yaml and fill in your keys)"
        )
        sys.exit(1)
    return yaml.safe_load(MODELS_YAML.read_text()) or {}


def discover_models(patterns: list[str] | None, all_models: bool) -> list[str]:
    models = load_models_yaml()
    if all_models:
        return sorted(models.keys())
    if not patterns:
        print("ERROR: provide --models or --all-models")
        sys.exit(1)
    matched: list[str] = []
    for name in sorted(models.keys()):
        if any(fnmatch.fnmatch(name, pat) for pat in patterns):
            matched.append(name)
    if not matched:
        print(f"ERROR: no models matched patterns: {patterns}")
        print(f"Available models: {', '.join(sorted(models))}")
        sys.exit(1)
    return matched


def _case_id(d: Path) -> int | None:
    """Extract the numeric task ID from V1/V2/Claw-Eval case names."""
    match = re.match(r"^(?:v\d+-|ce-)?[A-Za-z]?(\d+)", d.stem)
    if not match:
        return None
    return int(match.group(1))


def _case_sort_key(d: Path) -> tuple[int, int, str]:
    cid = _case_id(d)
    return (0, cid, d.name) if cid is not None else (1, sys.maxsize, d.name)


def _resolve_cases_dir(cases_dir: str | Path) -> Path:
    path = Path(cases_dir)
    if not path.is_absolute():
        for base in (WORKSPACE_ROOT, ASSET_ROOT):
            candidate = base / path
            if candidate.exists():
                return candidate
        path = WORKSPACE_ROOT / path
    return path


def job_timeout_s(
    case_dir: Path, override_minutes: float | None = None
) -> float | None:
    """Wall-clock bound for one job, or None when the user disabled it."""
    if override_minutes is not None:
        return None if override_minutes <= 0 else override_minutes * 60

    task_file = case_dir if case_dir.is_file() else case_dir / "task.json"
    limit_s = DEFAULT_TIME_LIMIT_S
    try:
        task = json.loads(task_file.read_text(encoding="utf-8"))
        limit_s = int(float(task["time_limit"]) * 60)
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return limit_s + BATCH_JOB_GRACE_S


class _Stoppable(Protocol):
    """The part of asyncio.subprocess.Process that stop_wedged_job uses.

    Narrow enough that a test can stand in a stub run which honours only
    the signals it chooses, which is how the SIGTERM-then-SIGKILL sequence
    is made observable without a real container.
    """

    @property
    def pid(self) -> int: ...

    async def communicate(self, input: bytes | None = None) -> tuple[bytes, bytes]: ...


async def stop_wedged_job(
    proc: _Stoppable, grace_s: float = JOB_KILL_GRACE_S
) -> tuple[bytes, bool]:
    """Stop a job that blew through its bound. Returns (output, escalated).

    SIGTERM first. clawbench-run installs a SIGTERM handler that raises
    KeyboardInterrupt and unwinds through `finally: docker_rm(container)`
    (run.py), so the container it started actually goes away. SIGKILL cannot
    be caught: it reaps the Python child while the container keeps running
    under the engine daemon, holding the CPU and memory this bound exists to
    reclaim and leaving one stale container behind per timed-out job.

    Escalates to SIGKILL only if the child is still alive after `grace_s`; a
    run wedged badly enough to ignore SIGTERM must not hold its slot open.
    The second element reports whether that escalation happened, so callers
    can log what actually occurred instead of claiming a clean teardown.
    """
    for sig in (signal.SIGTERM, signal.SIGKILL):
        try:
            os.killpg(proc.pid, sig)
        except (ProcessLookupError, OSError):
            # The group is already gone, so clawbench-run reached the end of
            # its own cleanup; nothing was escalated past SIGTERM.
            return b"", False
        try:
            stdout, _ = await asyncio.wait_for(proc.communicate(), timeout=grace_s)
            return stdout or b"", sig is signal.SIGKILL
        except (asyncio.TimeoutError, ProcessLookupError, OSError):
            continue
    return b"", True


def _all_cases_in(base: Path) -> list[Path]:
    return [p.parent for p in base.glob("*/task.json")]


def discover_cases(
    patterns: list[str] | None,
    all_cases: bool,
    case_range: str | None = None,
    cases_dir: str | Path = CASE_SUITES[DEFAULT_CASES_SUITE],
) -> list[Path]:
    base = _resolve_cases_dir(cases_dir)
    if all_cases:
        dirs = sorted(_all_cases_in(base), key=_case_sort_key)
    elif patterns:
        dirs = []
        for pat in patterns:
            expanded = []
            pat_path = Path(pat)
            if pat_path.is_absolute():
                anchor = Path(pat_path.anchor)
                expanded.extend(anchor.glob(str(pat_path.relative_to(anchor))))
            else:
                expanded.extend(WORKSPACE_ROOT.glob(pat))
                expanded.extend(ASSET_ROOT.glob(pat))
                expanded.extend(base.glob(pat))
            for d in expanded:
                if d.is_dir() and (d / "task.json").exists():
                    dirs.append(d)
    elif case_range:
        dirs = sorted(_all_cases_in(base), key=_case_sort_key)
    else:
        print("ERROR: provide --cases, --all-cases, or --case-range")
        sys.exit(1)

    # Apply numeric range filter
    if case_range:
        lo, hi = _parse_range(case_range)
        dirs = [d for d in dirs if (cid := _case_id(d)) is not None and lo <= cid <= hi]

    # Normalize directory aliases, not task.json links: two suite entries can
    # share a task file but still resolve extra_info relative to their own dirs.
    dirs = sorted(
        {d.resolve() for d in dirs}, key=lambda d: (_case_sort_key(d), d.as_posix())
    )
    if not dirs:
        print(
            "ERROR: no test-case paths matched "
            f"(cases_dir={base}, patterns={patterns}, range={case_range})"
        )
        sys.exit(1)
    return dirs


def _parse_range(r: str) -> tuple[int, int]:
    """Parse 'START-END' into (start, end) inclusive."""
    parts = r.split("-", 1)
    if len(parts) != 2:
        print(f"ERROR: --case-range must be START-END (e.g. 1-50), got '{r}'")
        sys.exit(1)
    try:
        lo, hi = int(parts[0]), int(parts[1])
    except ValueError:
        print(f"ERROR: --case-range values must be integers, got '{r}'")
        sys.exit(1)
    if lo > hi:
        print(f"ERROR: --case-range start must be <= end, got '{r}'")
        sys.exit(1)
    return lo, hi


# ---------------------------------------------------------------------------
# Job
# ---------------------------------------------------------------------------


def _path_identity(path: Path) -> tuple[str, str]:
    """Use portable paths for bundled/workspace cases; distinguish external roots."""
    path = path.resolve()
    for kind, root in (("workspace", WORKSPACE_ROOT), ("bundled", ASSET_ROOT)):
        if path.is_relative_to(root.resolve()):
            return kind, path.relative_to(root.resolve()).as_posix()
    return "external", path.as_posix()


@dataclass
class Job:
    model: str
    case_dir: Path
    case_name: str
    status: str = "pending"
    duration: float = 0.0
    proc: asyncio.subprocess.Process | None = field(default=None, repr=False)

    @property
    def case_id(self) -> str:
        return _identity_token(_path_identity(self.case_dir))

    @property
    def cases_dir(self) -> str:
        kind, path = _path_identity(self.case_dir.parent)
        if kind == "external":
            return self.case_dir.parent.name
        return f"bundled:{path}" if kind == "bundled" else path

    @property
    def label(self) -> str:
        return f"{self.cases_dir}/{self.case_name}"

    @property
    def job_id(self) -> str:
        return _identity_token((self.case_id, self.model))

    @property
    def log_name(self) -> str:
        safe_case = re.sub(r"[^a-zA-Z0-9_.-]", "-", self.case_name)
        return f"{safe_case}-{self.safe_model}-{self.job_id}.log"

    @property
    def safe_model(self) -> str:
        return re.sub(r"[/:]+", "--", self.model)


def _identity_token(parts: tuple[str, ...]) -> str:
    return hashlib.sha256(json.dumps(parts).encode()).hexdigest()[:20]


def _legacy_log_matches(log_path: Path, base_output: Path, job: Job) -> bool:
    """A basename-only log is reusable only with matching run provenance."""
    kind, path = _path_identity(job.case_dir)
    if kind == "external":
        # Legacy metadata deliberately retained only the basename for externals.
        return False
    # Legacy metadata used the platform's spelling, not POSIX separators.
    legacy_input = str(Path(path))
    expected_input = f"bundled:{legacy_input}" if kind == "bundled" else legacy_input
    try:
        # Use the child's terminal status line, not paths mentioned elsewhere
        # in stdout or unrelated runs with the same case/model in this batch.
        with log_path.open("rb") as log:
            log.seek(max(0, log.seek(0, os.SEEK_END) - 8192))
            tail = log.read().decode("utf-8", errors="replace").splitlines()[-3:]
        paths = {
            match[1]
            for line in tail
            if (
                match := re.fullmatch(
                    r"(?:NOT INTERCEPTED|INTERCEPTED(?: \+ JUDGE MATCH| but JUDGE "
                    r"(?:MISMATCH|INCONCLUSIVE))?) — results in (.+)",
                    line,
                )
            )
        }
        if len(paths) != 1:
            return False
        recorded_dir = Path(paths.pop())
        model_dir = base_output.resolve() / job.safe_model
        if recorded_dir.parent != model_dir or not recorded_dir.is_absolute():
            return False
        run_dir = recorded_dir.resolve()
        if run_dir != recorded_dir:
            return False
        meta = json.loads((run_dir / "run-meta.json").read_text(encoding="utf-8"))
    except (OSError, ValueError, RuntimeError):
        return False
    if not isinstance(meta, dict) or "batch_job_id" in meta:
        return False
    task = meta.get("task")
    return (
        meta.get("test_case") == job.case_name
        and meta.get("model") == job.model
        and isinstance(task, dict)
        and task.get("input_path_kind") == kind
        and task.get("input_path") == expected_input
    )


def _legacy_log_collisions(base_output: Path) -> set[str]:
    """A prior summary can reveal a collision even if one run overwrote another."""
    try:
        summary = json.loads((base_output / "batch-summary.json").read_text())
    except (OSError, ValueError):
        return set()
    if not isinstance(summary, dict) or not isinstance(
        rows := summary.get("jobs"), list
    ):
        return set()
    seen = set()
    collisions = set()
    for row in rows:
        if not isinstance(row, dict) or "job_id" in row:
            continue
        case, model = row.get("case"), row.get("model")
        if not isinstance(case, str) or not isinstance(model, str):
            continue
        name = f"{case}-{re.sub(r'[/:]+', '--', model)}.log"
        if name in seen:
            collisions.add(name)
        seen.add(name)
    return collisions


def apply_resume(jobs: list[Job], base_output: Path) -> int:
    log_dir = base_output / "batch-logs"
    collisions = _legacy_log_collisions(base_output)
    skipped = 0
    for job in jobs:
        if not (log_dir / job.log_name).is_file():
            legacy_log = log_dir / f"{job.case_name}-{job.safe_model}.log"
            if not legacy_log.is_file():
                continue
            if legacy_log.name in collisions or not _legacy_log_matches(
                legacy_log, base_output, job
            ):
                print(
                    f"[RESUME] Cannot attribute legacy log for {job.label} x {job.model}; rerunning."
                )
                continue
        job.status = "skipped"
        skipped += 1
    return skipped


def fmt_duration(s: float) -> str:
    m, sec = divmod(int(s), 60)
    return f"{m}m{sec:02d}s"


def ts() -> str:
    return datetime.now(timezone.utc).strftime("%H:%M:%S")


# ---------------------------------------------------------------------------
# Async runner
# ---------------------------------------------------------------------------

shutdown_event: asyncio.Event | None = None
running_procs: list[asyncio.subprocess.Process] = []


class StartupThrottle:
    """Ensure a minimum gap between consecutive container starts.

    Unlike a fixed per-index stagger, this adapts dynamically: whenever a
    semaphore slot frees up, the next job still waits until *min_interval*
    seconds have passed since the last container launch.
    """

    def __init__(self, min_interval: float) -> None:
        self._min_interval = min_interval
        self._lock = asyncio.Lock()
        self._last_start = 0.0

    async def wait(self) -> None:
        async with self._lock:
            now = time.monotonic()
            delay = self._last_start + self._min_interval - now
            if delay > 0:
                await asyncio.sleep(delay)
            self._last_start = time.monotonic()


async def run_job(
    job: Job,
    sem: asyncio.Semaphore,
    throttle: StartupThrottle,
    base_output: Path,
    log_dir: Path,
    all_jobs: list[Job],
    batch_start: float,
    no_upload: bool = False,
    harness: str | None = None,
    browser_runtime: str | None = None,
    browser_cdp_url: str | None = None,
    browser_runtime_options: str | None = None,
    judge: str | None = None,
    no_judge: bool = False,
    job_timeout: float | None = None,
) -> None:
    assert shutdown_event is not None
    try:
        async with sem:
            if shutdown_event.is_set():
                job.status = "skipped"
                return

            # Throttle container startup to avoid resource spikes
            await throttle.wait()

            # Re-check after throttle wait — Ctrl+C may have fired
            if shutdown_event.is_set():
                job.status = "skipped"
                return

            job.status = "running"
            print(f"[{ts()}] [START] {job.label} x {job.model}")
            print_progress(all_jobs, batch_start)

            log_path = log_dir / job.log_name
            start = time.monotonic()

            proc: asyncio.subprocess.Process | None = None
            try:
                cmd_parts = [
                    sys.executable,
                    "-m",
                    "clawbench.runner.run",
                    str(job.case_dir),
                    job.model,
                    "--output-dir",
                    str(base_output),
                    "--batch-job-id",
                    job.job_id,
                    "--no-build",
                ]
                if no_upload:
                    cmd_parts.append("--no-upload")
                if harness:
                    cmd_parts += ["--harness", harness]
                if browser_runtime:
                    cmd_parts += ["--browser-runtime", browser_runtime]
                    if browser_runtime in MANAGED_BROWSER_RUNTIMES:
                        cmd_parts.append("--hide-browser-viewer")
                if browser_cdp_url:
                    cmd_parts += ["--browser-cdp-url", browser_cdp_url]
                if browser_runtime_options:
                    cmd_parts += [
                        "--browser-runtime-options",
                        browser_runtime_options,
                    ]
                if no_judge:
                    cmd_parts.append("--no-judge")
                elif judge:
                    cmd_parts += ["--judge", judge]
                proc = await asyncio.create_subprocess_exec(
                    *cmd_parts,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.STDOUT,
                    cwd=str(WORKSPACE_ROOT),
                    start_new_session=True,
                )
                job.proc = proc
                running_procs.append(proc)
                bound = job_timeout_s(job.case_dir, job_timeout)
                host_timed_out = False
                killed_hard = False
                try:
                    stdout, _ = await asyncio.wait_for(
                        proc.communicate(), timeout=bound
                    )
                except asyncio.TimeoutError:
                    # The child is wedged past even its own host-side
                    # deadline. Signal it down through its own cleanup and
                    # keep the batch moving; stop_wedged_job explains why
                    # this is not a SIGKILL.
                    host_timed_out = True
                    print(
                        f"[{ts()}] HOST TIMEOUT {job.label} ({job.model}) "
                        f"after {int(bound or 0)}s — stopping"
                    )
                    stdout, killed_hard = await stop_wedged_job(proc)
                finally:
                    if proc in running_procs:
                        running_procs.remove(proc)
                    job.proc = None

                job.duration = time.monotonic() - start
                if host_timed_out:
                    if killed_hard:
                        # Say so plainly: SIGKILL skipped clawbench-run's
                        # own cleanup, so its container may still be up.
                        detail = (
                            f"SIGTERM ignored for {int(JOB_KILL_GRACE_S)}s, "
                            "escalated to SIGKILL; a container may have "
                            "survived this job"
                        )
                    else:
                        detail = "SIGTERM sent; clawbench-run cleaned up"
                    marker = (
                        f"\nbatch.py: host_timeout after {int(bound or 0)}s; {detail}\n"
                    )
                    stdout = (stdout or b"") + marker.encode()
                log_path.write_bytes(stdout or b"")

                if host_timed_out:
                    job.status = "error"
                elif proc.returncode == 0:
                    job.status = "passed"
                elif proc.returncode == 1:
                    job.status = "failed"
                elif proc.returncode == 3:
                    # run.py's own signal for "judge never rendered a verdict":
                    # kept out of "failed" so a judge outage cannot masquerade
                    # as the agent having failed the task.
                    job.status = "judge_inconclusive"
                else:
                    job.status = "error"
            except asyncio.CancelledError:
                job.duration = time.monotonic() - start
                # Only mark as error if a subprocess was actually running;
                # otherwise leave status for the outer handler to set "skipped".
                if proc is not None:
                    job.status = "error"
                    # Kill subprocess if still alive when we get cancelled.
                    # Use local `proc` — the inner finally already cleared job.proc.
                    if proc.returncode is None:
                        try:
                            os.killpg(proc.pid, signal.SIGKILL)
                        except (ProcessLookupError, OSError):
                            pass
                        if proc in running_procs:
                            running_procs.remove(proc)
                raise
            except Exception as e:
                job.duration = time.monotonic() - start
                job.status = "error"
                try:
                    log_path.write_text(f"batch.py: failed to run job: {e}\n")
                except OSError:
                    pass

            tag = job.status.upper()
            print(
                f"[{ts()}] [DONE] {job.label} x {job.model}: {tag} in {fmt_duration(job.duration)}"
            )
            print_progress(all_jobs, batch_start)

    except asyncio.CancelledError:
        # Task cancelled while waiting on semaphore, throttle wait, or
        # before subprocess was created.  "running" can appear here if
        # CancelledError hit after status was set but before proc started.
        if job.status not in ("passed", "failed", "error", "judge_inconclusive"):
            job.status = "skipped"
        raise


def print_progress(jobs: list[Job], start: float) -> None:
    done = sum(1 for j in jobs if j.status not in ("pending", "running"))
    running = sum(1 for j in jobs if j.status == "running")
    passed = sum(1 for j in jobs if j.status == "passed")
    failed = sum(1 for j in jobs if j.status in ("failed", "error"))
    inconclusive = sum(1 for j in jobs if j.status == "judge_inconclusive")
    elapsed = fmt_duration(time.monotonic() - start)
    print(
        f"[{ts()}] [BATCH] {done}/{len(jobs)} done | {running} running | "
        f"{passed} passed, {failed} failed, {inconclusive} judge-inconclusive | "
        f"{elapsed} elapsed",
        file=sys.stderr,
    )


# ---------------------------------------------------------------------------
# Summary
# ---------------------------------------------------------------------------


def print_summary(
    jobs: list[Job],
    elapsed: float,
    max_concurrent: int,
    browser_runtime: str = "local",
) -> None:
    print(f"\n{'=' * 60}")
    print("BATCH SUMMARY")
    print(f"{'=' * 60}")

    model_w = max((len(j.model) for j in jobs), default=5)
    case_w = max((len(j.label) for j in jobs), default=4)
    header = f"{'Model':<{model_w}}  {'Case':<{case_w}}  Status  Duration"
    print(header)
    print("-" * len(header))
    for j in jobs:
        tag = j.status.upper()
        print(
            f"{j.model:<{model_w}}  {j.label:<{case_w}}  {tag:<7}  {fmt_duration(j.duration)}"
        )

    totals = {}
    for j in jobs:
        totals[j.status] = totals.get(j.status, 0) + 1
    parts = [
        f"{totals.get(s, 0)} {s}"
        for s in ("passed", "failed", "error", "judge_inconclusive", "skipped")
        if totals.get(s)
    ]
    print(f"\nTotal: {len(jobs)} jobs | {' | '.join(parts)}")
    print(f"Total elapsed: {fmt_duration(elapsed)} (max_concurrent={max_concurrent})")

    # For failed/error jobs, print single-run commands the user can
    # copy-paste to debug with real-time noVNC.
    bad = [j for j in jobs if j.status in ("failed", "error")]
    if bad:
        print("\nTo debug a failed case, re-run it as a single run:")
        for j in bad[:10]:
            print(
                f"  uv run clawbench-run {j.case_dir} {j.model} "
                f"--browser-runtime {browser_runtime}"
            )
        if len(bad) > 10:
            print(f"  ... and {len(bad) - 10} more")


def print_run_stats(base_output: Path) -> None:
    """Print per-run statistics from output directories."""
    print(f"\n{'=' * 80}")
    print("PER-RUN STATS")
    print(f"{'=' * 80}")

    rows = []
    for model_dir in sorted(base_output.iterdir()):
        if not model_dir.is_dir() or model_dir.name.startswith("batch-"):
            continue
        for run_dir in sorted(model_dir.iterdir()):
            if not run_dir.is_dir():
                continue
            data = run_dir / "data"
            if not data.exists():
                continue

            # Parse case and model from run-meta.json or dir name
            meta_file = run_dir / "run-meta.json"
            if meta_file.exists():
                meta = json.loads(meta_file.read_text())
                case = meta.get("test_case", "?")
                model = meta.get("model", model_dir.name)
                intercepted = meta.get("intercepted", False)
                duration = meta.get("duration_seconds", 0)
                browser_runtime = meta.get("browser_runtime")
                provider_recording = bool(
                    isinstance(browser_runtime, dict)
                    and browser_runtime.get("recording_mode") == "provider"
                    and browser_runtime.get("recording_url")
                )
            else:
                case = run_dir.name
                model = model_dir.name
                intercepted = False
                duration = 0
                provider_recording = False

            # Count actions
            actions_file = data / "actions.jsonl"
            actions = (
                sum(1 for _ in open(actions_file))
                if actions_file.exists() and actions_file.stat().st_size > 0
                else 0
            )

            # Count screenshots
            ss_dir = data / "screenshots"
            screenshots = len(list(ss_dir.iterdir())) if ss_dir.is_dir() else 0

            # Recording size
            rec = data / "recording.mp4"
            rec_mb = rec.stat().st_size / (1024 * 1024) if rec.exists() else 0

            rows.append(
                {
                    "case": case,
                    "model": model,
                    "actions": actions,
                    "screenshots": screenshots,
                    "recording_mb": rec_mb,
                    "provider_recording": provider_recording,
                    "duration": duration,
                    "intercepted": intercepted,
                }
            )

    if not rows:
        print("  No run data found.")
        return

    RED = "\033[91m"
    RESET = "\033[0m"

    case_w = min(max(len(r["case"]) for r in rows), 50)
    model_w = max(len(r["model"]) for r in rows)
    header = f"{'Case':<{case_w}}  {'Model':<{model_w}}  Actions  Screenshots  Recording   Duration  Intercepted"
    print(header)
    print("-" * len(header))
    for r in rows:
        result = "yes" if r["intercepted"] else "no"
        case = r["case"][:case_w]
        # Flag abnormal runs: no actions, no screenshots, no recording, or very short duration
        abnormal = (
            r["actions"] == 0
            or r["screenshots"] == 0
            or (not r["provider_recording"] and r["recording_mb"] < 0.5)
            or r["duration"] < 30
        )
        recording = (
            "provider" if r["provider_recording"] else f"{r['recording_mb']:.1f} MB"
        )
        line = (
            f"{case:<{case_w}}  {r['model']:<{model_w}}  "
            f"{r['actions']:>7}  {r['screenshots']:>11}  "
            f"{recording:>10}  "
            f"{fmt_duration(r['duration']):>8}  {result}"
        )
        if abnormal:
            print(f"{RED}{line}{RESET}")
        else:
            print(line)

    total_pass = sum(1 for r in rows if r["intercepted"])
    abnormal_count = sum(
        1
        for r in rows
        if r["actions"] == 0
        or r["screenshots"] == 0
        or (not r["provider_recording"] and r["recording_mb"] < 0.5)
        or r["duration"] < 30
    )
    print(f"\n{total_pass}/{len(rows)} intercepted", end="")
    if abnormal_count:
        print(f"  |  {RED}{abnormal_count} abnormal{RESET}")
    else:
        print()


def write_summary_json(
    jobs: list[Job],
    base_output: Path,
    elapsed: float,
    max_concurrent: int,
    started_at: str,
    browser_runtime: str = "local",
) -> None:
    now = datetime.now(timezone.utc).isoformat()
    data = {
        "started_at": started_at,
        "finished_at": now,
        "elapsed_seconds": round(elapsed),
        "max_concurrent": max_concurrent,
        "browser_runtime": browser_runtime,
        "jobs": [
            {
                "model": j.model,
                "case": j.case_name,
                "cases_dir": j.cases_dir,
                "case_id": j.case_id,
                "job_id": j.job_id,
                "status": j.status,
                "duration_seconds": round(j.duration),
            }
            for j in jobs
        ],
        "totals": {
            s: sum(1 for j in jobs if j.status == s)
            for s in ("passed", "failed", "error", "judge_inconclusive", "skipped")
        },
    }
    (base_output / "batch-summary.json").write_text(json.dumps(data, indent=2))


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


async def async_main(args: argparse.Namespace) -> int:
    global shutdown_event
    shutdown_event = asyncio.Event()
    running_procs.clear()
    browser_runtime = getattr(args, "browser_runtime", None) or "local"
    if getattr(args, "max_concurrent", None) is None:
        args.max_concurrent = 1 if browser_runtime in MANAGED_BROWSER_RUNTIMES else 2
    if (
        browser_runtime in MANAGED_BROWSER_RUNTIMES
        and args.harness == "claude-code-chrome-extension"
    ):
        print(
            f"ERROR: {browser_runtime} runtime does not support the "
            "claude-code-chrome-extension harness"
        )
        return 1

    models = discover_models(args.models, args.all_models)
    cases = discover_cases(
        args.cases,
        args.all_cases,
        args.case_range,
        cases_dir=args.cases_dir,
    )

    # Interleave models: iterate cases in the outer loop so consecutive jobs
    # hit different API providers, reducing the chance of draining one API.
    jobs = [
        Job(model=m, case_dir=c, case_name=c.name)
        for c, m in itertools.product(cases, models)
    ]

    if not jobs:
        print("No jobs to run.")
        return 0

    print(
        f"Job matrix: {len(models)} model(s) x {len(cases)} case(s) = {len(jobs)} job(s)"
    )
    print(f"Browser runtime: {browser_runtime} (max_concurrent={args.max_concurrent})")
    for j in jobs:
        print(f"  {j.label} x {j.model}")

    if args.dry_run:
        return 0

    # Build image once — reuse run.py's spinner/progress helper so first-time
    # builds show a clear banner and live step counter instead of a wall of
    # apt/npm output.
    resolved_engine = detect_engine()
    # Ensure child run.py processes (and the imported helper below) use the
    # same engine as we just detected.
    os.environ["CONTAINER_ENGINE"] = resolved_engine
    from clawbench.runner import run as _run_mod

    _run_mod.docker_build(args.harness)

    if args.resume:
        base_output = Path(args.resume).resolve()
        if not base_output.exists():
            print(f"ERROR: --resume directory does not exist: {base_output}")
            return 1
        log_dir = base_output / "batch-logs"
        skipped = apply_resume(jobs, base_output)
        remaining = sum(1 for j in jobs if j.status == "pending")
        print(f"\n[RESUME] Reusing {base_output}")
        print(f"[RESUME] {skipped} job(s) already done, {remaining} remaining")
        if remaining == 0:
            print("[RESUME] All jobs already completed.")
            return 0
    else:
        batch_ts = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
        base_output = Path(args.output_dir).resolve() / f"batch-{batch_ts}"
        log_dir = base_output / "batch-logs"
    log_dir.mkdir(parents=True, exist_ok=True)

    sem = asyncio.Semaphore(args.max_concurrent)
    batch_start = time.monotonic()
    started_at = datetime.now(timezone.utc).isoformat()

    # Signal handling — asyncio-native
    sigint_count = 0
    all_tasks: list[asyncio.Task] = []
    loop = asyncio.get_running_loop()

    def on_signal() -> None:
        nonlocal sigint_count
        assert shutdown_event is not None
        sigint_count += 1
        shutdown_event.set()

        if sigint_count == 1:
            n_running = sum(1 for j in jobs if j.status == "running")
            print(
                f"\n[BATCH] Stopping — no new jobs will start. "
                f"Waiting for {n_running} running job(s) to finish..."
            )
            print("[BATCH] Press Ctrl+C again to kill running jobs.")
            # Cancel only non-running tasks so no new jobs start.
            # Running tasks are left alone — they'll finish naturally
            # and their clawbench-run subprocesses will clean up containers.
            for j, t in zip(jobs, all_tasks):
                if j.status != "running" and not t.done():
                    t.cancel()
        else:
            n_running = sum(1 for p in running_procs if p.returncode is None)
            print(f"\n[BATCH] Killing {n_running} running job(s)...")
            for proc in list(running_procs):
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except (ProcessLookupError, OSError):
                    pass
            for t in all_tasks:
                if not t.done():
                    t.cancel()

    loop.add_signal_handler(signal.SIGINT, on_signal)
    loop.add_signal_handler(signal.SIGTERM, on_signal)

    throttle = StartupThrottle(args.stagger_delay)

    async def _noop() -> None:
        """Placeholder for jobs already marked skipped (e.g. by --resume)."""

    all_tasks = [
        asyncio.create_task(_noop())
        if j.status == "skipped"
        else asyncio.create_task(
            run_job(
                j,
                sem,
                throttle,
                base_output,
                log_dir,
                jobs,
                batch_start,
                no_upload=args.no_upload,
                harness=args.harness,
                browser_runtime=browser_runtime,
                browser_cdp_url=getattr(args, "browser_cdp_url", None),
                browser_runtime_options=getattr(args, "browser_runtime_options", None),
                judge=args.judge,
                no_judge=args.no_judge,
                job_timeout=args.job_timeout,
            )
        )
        for j in jobs
    ]

    results = await asyncio.gather(*all_tasks, return_exceptions=True)

    # Mark cancelled jobs as skipped
    for j, r in zip(jobs, results):
        if isinstance(r, asyncio.CancelledError) and j.status == "pending":
            j.status = "skipped"

    # Restore default signal handling for cleanup phase
    loop.remove_signal_handler(signal.SIGINT)
    loop.remove_signal_handler(signal.SIGTERM)

    elapsed = time.monotonic() - batch_start
    print_summary(jobs, elapsed, args.max_concurrent, browser_runtime)
    write_summary_json(
        jobs,
        base_output,
        elapsed,
        args.max_concurrent,
        started_at,
        browser_runtime,
    )
    print(f"\nSummary written to {base_output / 'batch-summary.json'}")

    # Upload batch summary to HuggingFace
    if not args.no_upload:
        from clawbench.runner.run import load_runtime_env
        from clawbench.utils.hf_upload import hf_upload_enabled, upload_file

        env = load_runtime_env()
        hf_env = {
            "HF_TOKEN": env.get("HF_TOKEN", ""),
            "HF_REPO_ID": env.get("HF_REPO_ID", ""),
        }
        if hf_upload_enabled(hf_env):
            safe_ts = started_at.replace(":", "-")
            upload_file(
                base_output / "batch-summary.json",
                f"batch-summaries/{safe_ts}-batch-summary.json",
                hf_env,
            )

    print_run_stats(base_output)

    has_errors = any(j.status == "error" for j in jobs)
    return 1 if has_errors else 0


def main() -> None:
    ensure_workspace_templates()

    p = argparse.ArgumentParser(description="Run ClawBench model x case cross-product")
    p.add_argument(
        "--models",
        nargs="+",
        default=None,
        help="Model name patterns (matched against keys in models/models.yaml)",
    )
    p.add_argument(
        "--all-models", action="store_true", help="Use all models in models/models.yaml"
    )
    p.add_argument(
        "--cases", nargs="+", default=None, help="Glob patterns for case dirs"
    )
    case_source = p.add_mutually_exclusive_group()
    case_source.add_argument(
        "--cases-suite",
        choices=sorted(CASE_SUITES),
        default=None,
        help=f"Built-in case suite (default: {DEFAULT_CASES_SUITE})",
    )
    case_source.add_argument(
        "--cases-dir",
        default=None,
        help="Custom directory containing case subdirs",
    )
    p.add_argument(
        "--all-cases",
        action="store_true",
        help="Use all cases in the selected suite or custom cases dir",
    )
    p.add_argument("--case-range", default=None, help="Numeric ID range, e.g. 1-50")
    p.add_argument(
        "--max-concurrent",
        type=int,
        default=None,
        help="Max parallel jobs (default: 1 for managed runtimes, otherwise 2)",
    )
    p.add_argument("--output-dir", default="test-output", help="Base output directory")
    p.add_argument(
        "--job-timeout",
        type=float,
        default=None,
        help="Per-job wall-clock limit in minutes. Default: the case's own "
        "time_limit plus head-room for pull/copy/judge. 0 disables the bound.",
    )
    p.add_argument(
        "--stagger-delay",
        type=float,
        default=15,
        help="Min seconds between consecutive container starts — rolling start (default: 15)",
    )
    p.add_argument(
        "--dry-run", action="store_true", help="Print job matrix without running"
    )
    p.add_argument(
        "--no-upload",
        dest="no_upload",
        action="store_true",
        help="Skip HuggingFace upload for all runs",
    )
    p.add_argument(
        "--resume",
        default=None,
        metavar="BATCH_DIR",
        help=(
            "Resume a previous batch run: reuse its output directory and skip "
            "jobs with a matching source-qualified log (or an attributable legacy log)."
        ),
    )
    from clawbench.runner.run import DEFAULT_HARNESS, HARNESSES

    p.add_argument(
        "--harness",
        choices=HARNESSES,
        default=DEFAULT_HARNESS,
        help=f"Coding-agent harness (default: {DEFAULT_HARNESS})",
    )
    from clawbench.runner.run_support.browser_runtime import BROWSER_RUNTIME_CHOICES

    p.add_argument(
        "--browser-runtime",
        choices=BROWSER_RUNTIME_CHOICES,
        default=None,
        help=(
            "Browser runtime provider: local, remote-cdp, steel, browserbase, or kernel "
            "(default: local)"
        ),
    )
    p.add_argument(
        "--browser-cdp-url",
        default=None,
        help="CDP endpoint for --browser-runtime remote-cdp",
    )
    p.add_argument(
        "--browser-runtime-options",
        default=None,
        help="JSON object with provider-specific browser runtime options",
    )
    p.add_argument(
        "--judge",
        default="deepseek-v4-pro",
        help=(
            "Model name (key in models/models.yaml) used as LLM judge over "
            "intercepted HTTP requests. Pass = intercepted AND judge says match. "
            "Default: deepseek-v4-pro. Use --no-judge to disable."
        ),
    )
    p.add_argument(
        "--no-judge",
        dest="no_judge",
        action="store_true",
        help="Skip the LLM judge stage; pass = intercepted (stage 1 only)",
    )
    args = p.parse_args()
    if args.cases_dir is None:
        suite = args.cases_suite or DEFAULT_CASES_SUITE
        args.cases_dir = CASE_SUITES[suite]

    rc = asyncio.run(async_main(args))
    sys.exit(rc)


if __name__ == "__main__":
    main()
