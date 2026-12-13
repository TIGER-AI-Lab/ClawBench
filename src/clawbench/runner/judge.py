"""LLM judge for ClawBench: decide if an intercepted HTTP request fulfills the instruction.

Stage 2 of the two-stage scoring rubric:
  Stage 1 — request matches eval_schema regex+method (set by interceptor → run-meta.intercepted).
  Stage 2 — judge: given task instruction + intercepted request body, does the request
            actually do what the user asked?

Final pass = stage1 AND stage2.

Uses only stdlib (urllib.request) so no extra deps. Loads model config from models.yaml
the same way run.py does, supports api_type in
{openai-completions, openai-responses, anthropic-messages}.
"""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from datetime import UTC, datetime
from typing import Any


JUDGE_SYSTEM = """You are a strict evaluator for a web-agent benchmark.

A user gave a natural-language INSTRUCTION to an autonomous browser agent.
The agent navigated a real website and finally produced a single HTTP request
(URL + method + body) that we INTERCEPTED before it was sent to the server.

Decide whether this intercepted request, if it had been sent, would correctly
fulfill the user's instruction.

Rules:
- Match = the request would do what the user asked (right item, right action,
  right target, right quantity). Cosmetic differences (timestamps, session IDs,
  affiliate codes, etc.) are OK.
- Mismatch = the request does the wrong thing (wrong item, wrong action,
  wrong target, wrong quantity, missing required field per instruction).
- If the request is ambiguous or only partially correct, mark as mismatch.

Reply with ONLY a single-line JSON object, no markdown fences, no extra prose:
{"match": true|false, "reason": "<one short sentence>"}
"""


def _context_text(judge_context: dict[str, Any] | None) -> str:
    if not isinstance(judge_context, dict):
        return ""
    parts: list[str] = []
    rubric = judge_context.get("rubric")
    if isinstance(rubric, str) and rubric.strip():
        parts.append(f"Rubric:\n{rubric.strip()[:6000]}")
    reference = judge_context.get("reference_solution")
    if isinstance(reference, str) and reference.strip():
        parts.append(f"Reference solution:\n{reference.strip()[:6000]}")
    source = judge_context.get("source_task_yaml")
    if isinstance(source, str) and source.strip():
        parts.append(f"Source task YAML:\n{source.strip()[:6000]}")
    if not parts:
        return ""
    return (
        "\n\nHIDDEN JUDGE CONTEXT (not shown to the agent; use only for grading):\n"
        + "\n\n".join(parts)
    )


def format_run_anchor(
    run_timestamp: str | datetime | None = None,
    run_timezone: str | None = None,
) -> dict[str, str] | None:
    """Normalize a run start timestamp and timezone into a temporal anchor dict.

    Accepts ClawBench's ``YYYYMMDD-HHMMSS`` format (UTC by default), ISO-8601
    strings, or ``datetime`` instances. Returns ``None`` when missing or
    unparseable so callers never silently fall back to the current date.
    """
    if run_timestamp is None:
        return None
    dt: datetime | None = None
    tz_label = (run_timezone or "").strip() or None
    if isinstance(run_timestamp, datetime):
        dt = run_timestamp
    elif isinstance(run_timestamp, str):
        raw = run_timestamp.strip()
        if not raw:
            return None
        for fmt in ("%Y%m%d-%H%M%S", "%Y-%m-%d"):
            try:
                dt = datetime.strptime(raw, fmt)
                break
            except ValueError:
                continue
        if dt is None:
            try:
                iso = raw[:-1] + "+00:00" if raw.endswith("Z") else raw
                dt = datetime.fromisoformat(iso)
            except ValueError:
                return None
    else:
        return None

    if dt.tzinfo is not None:
        if tz_label is None:
            tz_label = dt.tzname() or dt.strftime("%z") or "UTC"
        ts_str = dt.isoformat()
    else:
        tz_label = tz_label or "UTC"
        if tz_label.upper() == "UTC":
            dt = dt.replace(tzinfo=UTC)
            ts_str = dt.isoformat().replace("+00:00", "Z")
        else:
            ts_str = dt.isoformat()

    return {
        "date": dt.strftime("%Y-%m-%d"),
        "weekday": dt.strftime("%A"),
        "timestamp": ts_str,
        "timezone": tz_label,
    }


def _anchor_text(run_anchor: dict[str, str] | None) -> str:
    if not run_anchor:
        return ""
    return (
        "RUN DATE (reference date for any relative date expressions such as "
        "'today', 'tomorrow', or 'next Saturday'):\n"
        f"  date: {run_anchor['date']} ({run_anchor['weekday']})\n"
        f"  timestamp: {run_anchor['timestamp']}\n"
        f"  timezone: {run_anchor['timezone']}\n\n"
    )


def _build_user_msg(
    instruction: str,
    intercept: dict[str, Any],
    judge_context: dict[str, Any] | None = None,
    run_anchor: dict[str, str] | None = None,
) -> str:
    req = intercept.get("request") or {}
    body = req.get("body")
    if isinstance(body, (dict, list)):
        body_str = json.dumps(body, ensure_ascii=False, indent=2)[:6000]
    else:
        body_str = str(body)[:6000] if body is not None else "(empty)"
    return (
        f"{_anchor_text(run_anchor)}"
        f"INSTRUCTION:\n{instruction}\n\n"
        f"INTERCEPTED REQUEST:\n"
        f"  url: {req.get('url')}\n"
        f"  method: {req.get('method')}\n"
        f"  body:\n{body_str}\n"
        f"{_context_text(judge_context)}\n"
    )


def _post_json(
    url: str, headers: dict[str, str], payload: dict[str, Any], timeout: int = 60
) -> dict[str, Any]:
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url, data=data, headers={**headers, "Content-Type": "application/json"}
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read())


def _gemini_openai_cfg(model_cfg: dict) -> dict:
    """Route a Gemini (google-generative-ai) judge through its OpenAI-compat API.

    Gemini's native root 404s on /chat/completions; the OpenAI-compatible surface
    lives at .../v1beta/openai. Normalize the base so a native root still works.
    """
    base = model_cfg["base_url"].rstrip("/")
    if "/openai" not in base:
        base = base + "/v1beta/openai"
    return {**model_cfg, "base_url": base}


def _call_openai_chat(model_cfg: dict, model_name: str, system: str, user: str) -> str:
    base = model_cfg["base_url"].rstrip("/")
    url = f"{base}/chat/completions"
    # Reasoning models (DeepSeek v4-pro, OpenAI o-series, etc.) silently burn
    # max_tokens on hidden reasoning_content. Give the budget enough headroom
    # that a few thousand reasoning tokens still leaves room for a JSON line.
    payload = {
        "model": model_name,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "max_tokens": 4096,
        "temperature": 0,
    }
    headers = {"Authorization": f"Bearer {model_cfg['api_key']}"}
    resp = _post_json(url, headers, payload)
    return resp["choices"][0]["message"].get("content") or ""


def _call_openai_responses(
    model_cfg: dict, model_name: str, system: str, user: str
) -> str:
    base = model_cfg["base_url"].rstrip("/")
    url = f"{base}/responses"
    payload = {
        "model": model_name,
        "instructions": system,
        "input": user,
        "max_output_tokens": 4096,
    }
    headers = {"Authorization": f"Bearer {model_cfg['api_key']}"}
    resp = _post_json(url, headers, payload)
    # /v1/responses returns output[].content[].text
    out = resp.get("output_text")
    if out:
        return out
    pieces: list[str] = []
    for item in resp.get("output", []):
        for c in item.get("content", []):
            if c.get("type") in ("output_text", "text"):
                pieces.append(c.get("text", ""))
    return "".join(pieces)


def _call_anthropic_messages(
    model_cfg: dict, model_name: str, system: str, user: str
) -> str:
    base = model_cfg["base_url"].rstrip("/")
    url = f"{base}/v1/messages"
    payload = {
        "model": model_name,
        "max_tokens": 4096,
        "system": system,
        "messages": [{"role": "user", "content": user}],
    }
    headers = {
        "x-api-key": model_cfg["api_key"],
        "anthropic-version": "2023-06-01",
    }
    resp = _post_json(url, headers, payload)
    return resp["content"][0]["text"]


def _coerce_match(value: object) -> bool | None:
    """Normalize a judge's `match` field into a tri-state verdict.

    Models answer with real booleans, but also with the *strings* "true" and
    "false", and occasionally with nothing at all. `bool("false")` is True, so
    a stringly-typed mismatch used to score as a pass; a missing key used to
    score as a hard mismatch rather than as inconclusive.
    """
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        token = value.strip().strip('".').lower()
        if token in {"true", "yes", "pass", "match"}:
            return True
        if token in {"false", "no", "fail", "mismatch"}:
            return False
    return None


def _parse_verdict(text: str) -> tuple[bool | None, str]:
    """Best-effort parse of the judge's reply into (match, reason)."""
    text = (text or "").strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text.startswith("json"):
            text = text[4:].strip()
    # Take first {...} block
    try:
        start = text.index("{")
        end = text.rindex("}") + 1
        obj = json.loads(text[start:end])
        return _coerce_match(obj.get("match")), str(obj.get("reason", ""))
    except (ValueError, json.JSONDecodeError):
        # Heuristic fallback
        low = text.lower()
        if (
            "match" in low
            and "true" in low
            and "false" not in low.split("true")[-1][:30]
        ):
            return True, text[:200]
        if "match" in low and "false" in low:
            return False, text[:200]
        return None, text[:200] or "unparseable"


def _run_judge(
    model_cfg: dict,
    judge_model_name: str,
    system: str,
    user: str,
    retries: int,
) -> dict[str, Any]:
    """Dispatch a judge call by api_type, parse the verdict; shared by both judges."""
    api_type = model_cfg.get("api_type", "openai-completions")
    last_err: Exception | None = None
    for attempt in range(retries + 1):
        try:
            if api_type == "openai-completions":
                raw = _call_openai_chat(model_cfg, judge_model_name, system, user)
            elif api_type == "google-generative-ai":
                # Gemini via its OpenAI-compatible endpoint (/v1beta/openai)
                raw = _call_openai_chat(
                    _gemini_openai_cfg(model_cfg), judge_model_name, system, user
                )
            elif api_type == "openai-responses":
                raw = _call_openai_responses(model_cfg, judge_model_name, system, user)
            elif api_type == "anthropic-messages":
                raw = _call_anthropic_messages(
                    model_cfg, judge_model_name, system, user
                )
            else:
                return {
                    "match": None,
                    "reason": f"unsupported judge api_type {api_type!r}",
                    "judge_model": judge_model_name,
                    "raw": None,
                    "error": "unsupported_api_type",
                }
            match, reason = _parse_verdict(raw)
            return {
                "match": match,
                "reason": reason,
                "judge_model": judge_model_name,
                "raw": raw,
                "error": None,
            }
        except Exception as e:
            last_err = e
            if attempt < retries:
                time.sleep(2**attempt)
    return {
        "match": None,
        "reason": f"judge_call_failed: {last_err}",
        "judge_model": judge_model_name,
        "raw": None,
        "error": str(last_err),
    }


def judge_request(
    model_cfg: dict,
    judge_model_name: str,
    instruction: str,
    intercept: dict[str, Any],
    *,
    judge_context: dict[str, Any] | None = None,
    run_timestamp: str | datetime | None = None,
    run_timezone: str | None = None,
    retries: int = 2,
) -> dict[str, Any]:
    """Judge an intercepted HTTP request (Stage-2 for interception-mode tasks).

    Returns dict with keys match/reason/judge_model/raw/error.
    """
    run_anchor = format_run_anchor(run_timestamp, run_timezone)
    user = _build_user_msg(instruction, intercept, judge_context, run_anchor=run_anchor)
    verdict = _run_judge(model_cfg, judge_model_name, JUDGE_SYSTEM, user, retries)
    verdict["run_date_anchor"] = run_anchor
    if run_anchor is None:
        verdict["run_date_anchor_missing"] = True
    return verdict


# Answer/rubric judge — for tasks whose success is a free-text answer or
# rubric-scored outcome (no single interceptable request). Enables importing
# rubric-based benchmarks (claw-eval, AssistantBench, WebVoyager) alongside the
# interception path.
ANSWER_JUDGE_SYSTEM = """You are a strict evaluator for a web-agent benchmark.

A user gave a natural-language INSTRUCTION to an autonomous browser agent. The
agent acted on real websites and produced a final ANSWER (and/or observable
outcome). Decide whether the agent fulfilled the instruction.

If a RUBRIC is provided, judge strictly against it. Otherwise judge whether the
ANSWER correctly and completely satisfies the instruction.

Rules:
- Match = the answer/outcome does what the user asked (right result, complete,
  correct). Cosmetic differences are OK.
- Mismatch = wrong, incomplete, hallucinated, or unsupported by evidence.
- If ambiguous or only partially correct, mark as mismatch.

Reply with ONLY a single-line JSON object, no markdown fences, no extra prose:
{"match": true|false, "reason": "<one short sentence>"}
"""


# judge_context keys the answer judge reads, labelled to the judge by key.
# Every one of these must be a declared property of judge_context in
# test-cases/task.schema.json, which sets additionalProperties: false: a key
# only listed here is unreachable, because no schema-valid task can set it.
# tests/test_answer_judge.py holds the two lists together.
ANSWER_CONTEXT_KEYS = (
    "rubric",
    "reference_solution",
    "gold_answer",
    "source_task_yaml",
)


def _build_answer_msg(
    instruction: str,
    answer: str,
    judge_context: dict[str, Any] | None,
    run_anchor: dict[str, str] | None = None,
) -> str:
    rubric = ""
    if isinstance(judge_context, dict):
        pieces = []
        for key in ANSWER_CONTEXT_KEYS:
            value = judge_context.get(key)
            if isinstance(value, str) and value.strip():
                pieces.append(f"{key}:\n{value.strip()[:6000]}")
        if pieces:
            rubric = "\n\nRUBRIC:\n" + "\n\n".join(pieces)
    answer_text = (answer or "").strip()[:8000] or "(the agent produced no answer)"
    return (
        f"{_anchor_text(run_anchor)}"
        f"INSTRUCTION:\n{instruction}\n\nAGENT ANSWER:\n{answer_text}\n{rubric}\n"
    )


def judge_answer(
    model_cfg: dict,
    judge_model_name: str,
    instruction: str,
    answer: str,
    *,
    judge_context: dict[str, Any] | None = None,
    run_timestamp: str | datetime | None = None,
    run_timezone: str | None = None,
    retries: int = 2,
) -> dict[str, Any]:
    """Judge a free-text agent answer/outcome against the instruction (+ rubric).

    Returns the same dict shape as judge_request (match/reason/judge_model/raw/error).
    """
    run_anchor = format_run_anchor(run_timestamp, run_timezone)
    user = _build_answer_msg(
        instruction, answer, judge_context, run_anchor=run_anchor
    )
    verdict = _run_judge(
        model_cfg, judge_model_name, ANSWER_JUDGE_SYSTEM, user, retries
    )
    verdict["run_date_anchor"] = run_anchor
    if run_anchor is None:
        verdict["run_date_anchor_missing"] = True
    return verdict
