"""Small helpers shared across ClaudeX. No third-party imports anywhere."""

from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

# ---------------------------------------------------------------- text ----

_SLUG_RE = re.compile(r"[^a-z0-9]+")


def slugify(text: str, max_len: int = 48) -> str:
    s = _SLUG_RE.sub("-", text.lower()).strip("-")
    return (s[:max_len].rstrip("-")) or "untitled"


def sha256_of(*parts: object) -> str:
    h = hashlib.sha256()
    for p in parts:
        h.update(repr(p).encode("utf-8", "replace"))
    return h.hexdigest()


def estimate_tokens(text: str) -> int:
    """Rough but stable estimate: ~4 characters per token for English prose."""
    return max(1, len(text) // 4)


def truncate(text: str, max_chars: int, note: str = "\n\n...[truncated]") -> str:
    if len(text) <= max_chars:
        return text
    return text[: max_chars - len(note)] + note


# A fenced block at the start of a line: ```lang ... ```. Line-anchored so an
# inline mention such as ```` ```text ```` in prose is not taken for a fence.
_FENCE_RE = re.compile(r"^[ \t]*```[ \t]*([\w+-]*)[^\n]*\n(.*?)^[ \t]*```", re.S | re.M)


def _fences(text: str) -> list[tuple[str, str]]:
    """Every fenced block as (language, body), in document order."""
    return [(m.group(1).lower(), m.group(2)) for m in _FENCE_RE.finditer(text)]


def _first_balanced(text: str, max_starts: int = 40):
    """Parse the first balanced {...} or [...] that is valid JSON."""
    tried = 0
    for start, ch in enumerate(text):
        if ch not in "{[":
            continue
        tried += 1
        if tried > max_starts:
            return None
        opener, closer = ch, "}" if ch == "{" else "]"
        depth, in_str, esc = 0, False, False
        for i in range(start, len(text)):
            c = text[i]
            if in_str:
                if esc:
                    esc = False
                elif c == "\\":
                    esc = True
                elif c == '"':
                    in_str = False
                continue
            if c == '"':
                in_str = True
            elif c == opener:
                depth += 1
            elif c == closer:
                depth -= 1
                if depth == 0:
                    try:
                        return json.loads(text[start:i + 1])
                    except Exception:
                        break
    return None


def extract_json(text: str) -> dict | list | None:
    """Pull a JSON object/array out of a model reply.

    Order: ```json fences (last first - a reply's own payload comes after any
    examples), then untagged fences, then the bare reply. Fences in other
    languages (```text, ```mermaid, ```python) are never parsed: picking the
    first fence of any kind used to drop every decision from sections that
    contained a diagram or a code sample.
    """
    if not text:
        return None
    fences = _fences(text)
    tagged = [body for lang, body in fences if lang == "json"]
    untagged = [body for lang, body in fences if lang == ""]
    for body in [*reversed(tagged), *untagged]:
        try:
            return json.loads(body.strip())
        except Exception:
            found = _first_balanced(body)
            if found is not None:
                return found
    stripped = text.strip()
    try:
        return json.loads(stripped)
    except Exception:
        pass
    # Only scan the bare text when no fence held JSON, and skip code blocks
    # so a brace inside a code sample cannot be mistaken for the payload.
    return _first_balanced(_FENCE_RE.sub("", stripped) if fences else stripped)


METADATA_KEYS = ("decisions", "covered", "not_covered", "open_questions")


def section_metadata(text: str) -> dict:
    """The machine-readable block that closes a section, or {}.

    A section can carry example JSON (API payloads, schemas) as well as its
    own metadata block. The metadata block is the last ```json fence whose
    object has a decisions/covered/open_questions key.
    """
    for lang, body in reversed(_fences(text or "")):
        if lang not in {"json", ""}:
            continue
        try:
            data = json.loads(body.strip())
        except Exception:
            data = _first_balanced(body)
        if isinstance(data, dict) and any(k in data for k in METADATA_KEYS):
            return data
    return {}


def strip_metadata_block(text: str) -> str:
    """Remove only the section's closing metadata block, keeping JSON examples."""
    matches = list(_FENCE_RE.finditer(text or ""))
    for m in reversed(matches):
        if m.group(1).lower() not in {"json", ""}:
            continue
        body = m.group(2)
        try:
            data = json.loads(body.strip())
        except Exception:
            data = _first_balanced(body)
        if isinstance(data, dict) and any(k in data for k in METADATA_KEYS):
            return (text[:m.start()] + text[m.end():]).strip()
    return (text or "").strip()


def strip_json_blocks(text: str) -> str:
    """Remove every fenced json block - for compact model context, not display."""
    return re.sub(r"```json\s*.+?```", "", text, flags=re.S).strip()


def score_text(value, width: int = 0) -> str:
    """Render a rubric score, distinguishing "unscored" from "scored zero"."""
    text = "--" if value is None else f"{float(value):.0f}"
    return text.rjust(width) if width else text


def mean_score(values) -> float | None:
    """Average only the phases that actually have a score."""
    real = [float(v) for v in values if v is not None]
    return sum(real) / len(real) if real else None


# ---------------------------------------------------------------- time ----


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def human_duration(seconds: float) -> str:
    if seconds < 60:
        return f"{seconds:.1f}s"
    m, s = divmod(int(seconds), 60)
    if m < 60:
        return f"{m}m {s}s"
    h, m = divmod(m, 60)
    return f"{h}h {m}m"


# ------------------------------------------------------------------ io ----


def read_json(path: Path, default=None):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return default
    except json.JSONDecodeError as exc:
        raise SystemExit(f"{path} is not valid JSON: {exc}")


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    # On Windows, replacing a file fails while any other handle has it open
    # (a reader such as the web edition, an editor, an antivirus scan). Those
    # handles are short-lived, so wait briefly instead of losing the save.
    for attempt in range(20):
        try:
            tmp.replace(path)
            return
        except PermissionError:
            if attempt == 19:
                raise
            time.sleep(0.05 * (attempt + 1))


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


# --------------------------------------------------------------- retry ----


class RetryableError(Exception):
    """Transient failure worth retrying (429, 5xx, timeouts)."""


def retry(fn, attempts: int = 4, base_delay: float = 1.5, on_retry=None):
    last = None
    for i in range(attempts):
        try:
            return fn()
        except RetryableError as exc:
            last = exc
            if i == attempts - 1:
                break
            delay = base_delay * (2**i)
            if on_retry:
                on_retry(i + 1, attempts, delay, exc)
            time.sleep(delay)
    raise last if last else RuntimeError("retry called with zero attempts")


# ------------------------------------------------------------- console ----


class Console:
    """Terminal output with colour when the terminal supports it."""

    COLORS = {
        "reset": "\033[0m", "dim": "\033[2m", "bold": "\033[1m",
        "red": "\033[31m", "green": "\033[32m", "yellow": "\033[33m",
        "blue": "\033[34m", "magenta": "\033[35m", "cyan": "\033[36m",
    }

    def __init__(self, quiet: bool = False, color: bool | None = None):
        self.quiet = quiet
        if color is None:
            color = sys.stdout.isatty() and os.environ.get("NO_COLOR") is None
        self.color = bool(color)

    def _c(self, text: str, name: str) -> str:
        if not self.color or name not in self.COLORS:
            return text
        return f"{self.COLORS[name]}{text}{self.COLORS['reset']}"

    def say(self, text: str = "") -> None:
        if not self.quiet:
            print(text, flush=True)

    def step(self, text: str) -> None:
        self.say(f"  {self._c('->', 'cyan')} {text}")

    def head(self, text: str) -> None:
        self.say()
        self.say(self._c(text, "bold"))

    def ok(self, text: str) -> None:
        self.say(f"  {self._c('OK', 'green')} {text}")

    def warn(self, text: str) -> None:
        if not self.quiet:
            print(f"  {self._c('!!', 'yellow')} {text}", flush=True)

    def err(self, text: str) -> None:
        print(f"  {self._c('XX', 'red')} {text}", file=sys.stderr, flush=True)

    def dim(self, text: str) -> None:
        self.say(f"     {self._c(text, 'dim')}")
