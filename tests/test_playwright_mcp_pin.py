"""Ensure Playwright MCP launchers use their Dockerfile-installed binary."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from clawbench.runner.run_support import provenance

ROOT = Path(__file__).resolve().parents[1] / "src/clawbench/runtime/harnesses"
BINARY = "/usr/local/bin/playwright-mcp"


@pytest.mark.parametrize(
    ("harness", "command_pattern"),
    [
        ("claude-code", rf'"command":\s*"{BINARY}"'),
        ("codex", rf'command\s*=\s*"{BINARY}"'),
        ("opencode", rf'"command":\s*\[\s*"{BINARY}"'),
        ("claw-code", rf'"command":\s*"{BINARY}"'),
    ],
)
def test_playwright_mcp_uses_image_pin(harness: str, command_pattern: str) -> None:
    """The version recorded in provenance is the one installed into the image.

    Launching its absolute binary path avoids a second, potentially different
    package resolution by npx. The setup template should not repeat the pin.
    """
    setup = (ROOT / harness / f"setup-{harness}.sh").read_text(encoding="utf-8")
    # Exclude comments (claw-code explains why the former npx launch was slow).
    active_lines = "\n".join(
        line for line in setup.splitlines() if not line.lstrip().startswith("#")
    )
    assert re.search(command_pattern, active_lines)
    assert '"@playwright/mcp"' not in active_lines
    assert '"--cdp-endpoint"' in active_lines
    pins = provenance.harness_pins(harness)
    assert re.fullmatch(r"\d+\.\d+\.\d+", pins["@playwright/mcp"])
    run = (ROOT / harness / f"run-{harness}.sh").read_text(encoding="utf-8")
    assert f'pkill -f "@playwright/mcp|{BINARY}"' in run
