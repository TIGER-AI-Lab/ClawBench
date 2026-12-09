"""Exercise process exits through the shell harness and host result collector."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from clawbench.runner.run_support.results import (
    classify_run,
    collect_run_metrics,
    ensure_interception,
)

HARNESS_ROOT = Path(__file__).resolve().parents[1] / "src/clawbench/runtime/harnesses"


@pytest.mark.skipif(os.name == "nt" or not shutil.which("bash"), reason="requires Bash")
@pytest.mark.parametrize(
    ("mode", "exit_code", "stop_reason", "category"),
    [
        ("0", 0, "agent_exited", "model_not_intercepted"),
        ("7", 7, "agent_failed", "infra_failure"),
        ("timeout", None, "time_limit_exceeded", "model_not_intercepted"),
        ("matched", None, "eval_matched", "intercepted"),
    ],
)
def test_opencode_process_status(
    tmp_path: Path,
    mode: str,
    exit_code: int | None,
    stop_reason: str,
    category: str,
) -> None:
    data = tmp_path / "data"
    data.mkdir()
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    agent = bin_dir / "opencode"
    agent.write_text(
        f"#!{sys.executable}\n"
        "import os, sys\n"
        "from pathlib import Path\n"
        "data = Path(os.environ['TEST_DATA_DIR'])\n"
        "(data / 'actions.jsonl').write_text('{\"type\":\"click\"}\\n')\n"
        "(data / 'requests.jsonl').write_text('{\"url\":\"https://example.test\"}\\n')\n"
        "print('{\"model_output\":{}}', flush=True)\n"
        "(data / '.fake-ready').touch()\n"
        "if os.environ['TEST_MODE'] in ('timeout', 'matched'):\n"
        "    os.execlp('sleep', 'sleep', '30')\n"
        "sys.exit(int(os.environ['TEST_MODE']))\n"
    )
    agent.chmod(0o755)
    setup = tmp_path / "setup.sh"
    setup.write_text("#!/bin/bash\nexit 0\n")
    setup.chmod(0o755)
    emitter = tmp_path / "usage-emitter.py"
    emitter.write_text("")

    # Run the real harness, replacing only its container paths and external
    # services. Its child process, watchdog, wait and result files stay real.
    helper = tmp_path / "agent-status.sh"
    helper_source = HARNESS_ROOT / "base/agent-status.sh"
    if helper_source.exists():
        helper.write_text(helper_source.read_text().replace("/data/", f"{data}/"))
    script = (HARNESS_ROOT / "opencode/run-opencode.sh").read_text()
    for original, replacement in (
        ("/setup-opencode.sh", str(setup)),
        ("/agent-status.sh", str(helper)),
        ("/usage-emitter.py", str(emitter)),
        ("/root/workspace", str(tmp_path / "workspace")),
        ("/my-info", str(tmp_path / "my-info")),
        ("/data/", f"{data}/"),
    ):
        script = script.replace(original, replacement)
    script = script.replace(
        "set -e\n",
        "set -e\n"
        "curl() { return 0; }\n"
        "pkill() { return 0; }\n"
        "sleep() {\n"
        '  if [ "$1" = 3 ]; then\n'
        "    for _ in $(seq 1 200); do\n"
        '      [ -f "$TEST_DATA_DIR/.fake-ready" ] && return 0\n'
        "      command sleep 0.01\n"
        "    done\n"
        "    return 1\n"
        "  fi\n"
        "  command sleep 0.01\n"
        "}\n",
        1,
    )
    if mode == "matched":
        (data / ".stop-requested").touch()
    env = {
        **os.environ,
        "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}",
        "API_TYPE": "openai-completions",
        "MODEL_NAME": "test-model",
        "INSTRUCTION": "test task",
        "CLAWBENCH_BROWSER_CDP_URL": "ws://example.test/devtools",
        "TIME_LIMIT_S": "0" if mode == "timeout" else "60",
        "TEST_DATA_DIR": str(data),
        "TEST_MODE": mode,
    }
    completed = subprocess.run(
        ["bash", "-c", script], env=env, capture_output=True, text=True, timeout=10
    )
    assert completed.returncode == 0, completed.stdout + completed.stderr
    assert (data / ".stop-reason").read_text().strip() == stop_reason
    ensure_interception(tmp_path)
    result = classify_run(
        tmp_path, intercepted=mode == "matched", recording_required=False
    )
    assert result["metrics"]["agent_exit_code"] == exit_code
    assert result["metrics"]["stop_reason"] == stop_reason
    assert result["metrics"]["actions"] == 1
    assert result["result_category"] == category


@pytest.mark.parametrize("value", [None, 0, 1, 255])
def test_collect_agent_exit_code(tmp_path: Path, value: int | None) -> None:
    data = tmp_path / "data"
    data.mkdir()
    (data / "agent-exit-code.json").write_text(json.dumps(value))
    assert collect_run_metrics(tmp_path)["agent_exit_code"] == value


@pytest.mark.parametrize("content", [None, "", "broken", "true", "-1", "256", '"1"'])
def test_missing_or_invalid_agent_exit_code(
    tmp_path: Path, content: str | None
) -> None:
    data = tmp_path / "data"
    data.mkdir()
    if content is not None:
        (data / "agent-exit-code.json").write_text(content)
    assert collect_run_metrics(tmp_path)["agent_exit_code"] is None
