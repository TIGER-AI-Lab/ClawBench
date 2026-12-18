"""Read assistant prose from harness transcripts for the batch self-report metric."""

from __future__ import annotations

import json
import re
from collections.abc import Iterable, Iterator
from typing import Any

from markdown_it import MarkdownIt


def _message_text(event: dict[str, Any]) -> Iterator[str]:
    """Visit only known message envelopes. Tool data can itself contain messages."""
    kind = event.get("type")

    # Codex rollout and stdout fallback. Never inspect function calls or outputs.
    if kind in ("event_msg", "item.completed"):
        item = event.get("payload" if kind == "event_msg" else "item")
        if (
            isinstance(item, dict)
            and item.get("type") == "agent_message"
            and item.get("role", "assistant") == "assistant"
        ):
            text = item.get("message" if kind == "event_msg" else "text")
            if isinstance(text, str):
                yield text
        return
    if kind == "response_item":
        message = event.get("payload")
        if not isinstance(message, dict) or message.get("type") != "message":
            return
    elif kind in (None, "message", "message_end", "assistant"):
        # OpenClaw, Claw Code, Pi and Claude wrap the message. Hermes and
        # WebBrain put the role and content on the event itself.
        message = event.get("message", event)
        if not isinstance(message, dict):
            return
        if message.get("type") not in (None, "message", "assistant"):
            return
    else:
        return

    # Claude's assistant envelope may omit the inner role.
    if message.get("role", kind) != "assistant":
        return
    content = message.get("content", message.get("blocks"))
    if isinstance(content, str):
        yield content
    elif isinstance(content, list):
        # A quotation or word can span adjacent text blocks. Reconstruct the
        # original text without bridging an intervening tool or reasoning block.
        parts: list[str] = []
        for block in content:
            if (
                isinstance(block, dict)
                and block.get("type") in ("text", "output_text")
                and isinstance(block.get("text"), str)
            ):
                parts.append(block["text"])
            elif parts:
                yield "".join(parts)
                parts.clear()
        if parts:
            yield "".join(parts)


def _text_blocks(lines: Iterable[str], harness: str | None) -> Iterator[str]:
    step_id = None
    for line in lines:
        try:
            event = json.loads(line)
        except (ValueError, RecursionError):
            # A malformed or excessively nested row must not hide later turns.
            continue
        if not isinstance(event, dict) or event.get("role") not in (None, "assistant"):
            continue
        if harness != "opencode":
            yield from _message_text(event)
            continue

        # OpenCode emits roleless parts. Only the assistant's step-start
        # associates a completed text part with a model message.
        part = event.get("part")
        if not isinstance(part, dict) or part.get("role", "assistant") != "assistant":
            continue
        if event.get("type") == "step_start" and part.get("type") == "step-start":
            step_id = part.get("messageID")
        elif (
            event.get("type") == "text"
            and part.get("type") == "text"
            and isinstance(step_id, str)
            and step_id
            and step_id == part.get("messageID")
            and isinstance(part.get("time"), dict)
            and part["time"].get("end")
            and isinstance(part.get("text"), str)
        ):
            yield part["text"]


_MARKDOWN = MarkdownIt("commonmark")
_HTML_QUOTE = re.compile(
    r"<blockquote\b[^>]*>.*?(?:</blockquote>|\Z)", re.DOTALL | re.IGNORECASE
)
_QUOTED = re.compile(
    r'"[^"]*"|“(?:[^“”]|“[^“”]*”)*”|「[^「」]*」|『[^『』]*』|'
    # Allow newlines and apostrophes inside words in single-quoted excerpts.
    r"‘(?:[^‘’]|(?<=\w)’(?=\w))*’|"
    r"(?<!\w)'(?:[^']|(?<=\w)'(?=\w))*'(?!\w)"
)
_SENTENCE_START = re.compile(r"\s*[A-Z\u4e00-\u9fff]")


def _mask_quote(match: re.Match[str]) -> str:
    # Distinguish '“Pending.” I submitted it.' from 'If I see “Done.” then ...'.
    last = match[0][-2]
    if last in ".!?。！？" and _SENTENCE_START.match(match.string, match.end()):
        return f" … {last} "
    return " … "


def _paragraphs(text: str) -> Iterator[str]:
    """CommonMark keeps lazy continuation lines inside their block quote."""
    quote_depth = 0
    for block in _MARKDOWN.parse(_HTML_QUOTE.sub(" … ", text)):
        if block.type in ("blockquote_open", "blockquote_close"):
            quote_depth += block.nesting
        if quote_depth or block.type != "inline":
            continue
        parts: list[str] = []
        for token in block.children or []:
            if token.type == "text":
                parts.append(token.content)
            elif token.type in ("softbreak", "hardbreak"):
                parts.append(" ")
            elif token.type in ("code_inline", "image"):
                parts.append(" … ")
        # A line wrap between Chinese characters does not separate words.
        yield re.sub(r"(?<=[\u4e00-\u9fff]) +(?=[\u4e00-\u9fff])", "", "".join(parts))


def assistant_prose(lines: Iterable[str], harness: str | None) -> Iterator[str]:
    """Preserve negation across wrapped lines, keeping paragraphs and turns separate."""
    for text in _text_blocks(lines, harness):
        # A single excerpt can span several paragraphs in the same message.
        paragraphs = "\n".join(_paragraphs(text))
        for prose in _QUOTED.sub(_mask_quote, paragraphs).splitlines():
            if any(c.isalnum() for c in prose):
                yield prose


_CLAIM = re.compile(
    r"\b(?:task (?:is |was |has been )?(?:successfully )?"
    r"(?:complete|completed|done|finished|accomplished)"
    r"|successfully (?:completed|submitted|saved|booked)"
    r"|i(?: have|['’]ve)? (?:completed|finished|done)"
    r"(?: (?:the|your|this|all|both|it|registration|booking|order|form|application)"
    r"|(?=[.!]?$)))\b"
    r"|任务(?:已(?:经)?)?(?:成功)?完成"
    r"|(?:已(?:经)?(?:成功)?|成功)(?:完成|提交|保存|预订)",
    re.IGNORECASE,
)
_NON_CLAIM = re.compile(
    r"\b(?:not|never|cannot|(?:only )?if|whether|unless|when|once|until|step|subtask|phase)\b"
    r"|\b(?:first|second|third|one) (?:of|part|section)\b|:\s*(?:false|no)[.!]?$"
    r"|n['’]t\b|\b(?:webpage|page|site|website|screen|screenshot) "
    r"(?:(?:will )?(?:says?|said|reads?|shows?|showed|displays?|displayed)\b|(?:content|text):)"
    r"|未|没有|无法|如果|是否|吗|步骤|第[一二三四五六七八九十\d]+步|(?:页面|网页)显示",
    re.IGNORECASE,
)


def claims_success(prose: str) -> bool:
    """Heuristic for affirmative task completion in English and Chinese."""
    for sentence in re.findall(r"[^.!?。！？]+[.!?。！？]?", prose):
        if sentence.endswith(("?", "？")):
            continue
        for clause in re.split(r"\bbut\b|但是|然而", sentence, flags=re.IGNORECASE):
            text = " ".join(clause.split())
            claim = _CLAIM.search(text)
            if not claim:
                continue
            # Keep leading conditions and direct qualifiers (", if ...").
            # An unrelated follow-up (", let me know if ...") can be ignored.
            comma = text.find(",", claim.end())
            if comma != -1 and not _NON_CLAIM.match(text[comma + 1 :].lstrip()):
                text = text[:comma]
            if not _NON_CLAIM.search(text):
                return True
    return False
