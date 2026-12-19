"""Shared case-selection grammar for the TUI and the batch runner."""

from __future__ import annotations

import re
from collections.abc import Sequence

_CASE_NAME_RE = re.compile(r"^(?:v\d+-)?(\d+)([a-z]?)(?=-|$)", re.IGNORECASE)
_RANGE_RE = re.compile(r"(\d+)\s*-\s*(\d+)")


def case_numeric_id(case: str) -> int | None:
    """Return the numeric task ID of a case name, if it has one."""
    match = _CASE_NAME_RE.match(case)
    return int(match.group(1)) if match else None


def select_cases(raw: str, cases: Sequence[str]) -> tuple[list[str], list[str]]:
    """Parse a case selection into matched case names.

    The grammar is the one the TUI advertises: ``*``, comma-separated
    numeric ranges (``1-50``) and individual IDs (``369``, ``1065b``,
    ``v2-1065b``). Returns ``(matched, unknown_parts)`` so callers can
    report fragments that matched nothing instead of dropping them.
    """
    if raw.strip() == "*":
        return list(cases), []

    # Build token map: V1 accepts '001' and '1'; V2 accepts 'v2-1065b',
    # '1065b', and numeric '1065' for range-like selection.
    id_map: dict[str, list[str]] = {}
    for case in cases:
        tokens = {case.lower()}
        match = _CASE_NAME_RE.match(case)
        if match:
            num, suffix = match.group(1), match.group(2)
            label = f"{num}{suffix}".lower()
            tokens.update({num, num.lstrip("0") or "0", label})
            if case.lower().startswith("v"):
                tokens.add(f"v2-{label}")
        for token in tokens:
            id_map.setdefault(token, []).append(case)

    selected: list[str] = []
    unknown: list[str] = []

    def add_case(case: str) -> None:
        if case not in selected:
            selected.append(case)

    for part in raw.split(","):
        part = part.strip()
        if not part:
            continue
        range_match = _RANGE_RE.fullmatch(part)
        if range_match:
            lo, hi = int(range_match.group(1)), int(range_match.group(2))
            if lo > hi:
                unknown.append(part)
                continue
            for case in cases:
                cid = case_numeric_id(case)
                if cid is not None and lo <= cid <= hi:
                    add_case(case)
        else:
            hits = id_map.get(part.lower(), [])
            if not hits:
                unknown.append(part)
            for case in hits:
                add_case(case)

    return selected, unknown
