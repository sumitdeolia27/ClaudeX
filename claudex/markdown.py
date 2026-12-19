"""Minimal, safe Markdown to HTML for the report. Standard library only.

Covers what model-written sections actually use: ATX headings, paragraphs,
emphasis, inline code, links, fenced code, pipe tables, block quotes, rules
and nested lists. All source text is HTML-escaped before any markup is added,
so raw HTML in a section is shown as text and never executed.
"""

from __future__ import annotations

import html
import re

_COMMENT_RE = re.compile(r"<!--.*?-->", re.S)
_FENCE_OPEN_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})\s*([\w+-]*)")
_HEADING_RE = re.compile(r"^ {0,3}(#{1,6})\s+(.*?)\s*#*\s*$")
_HR_RE = re.compile(r"^ {0,3}([-*_])(?:\s*\1){2,}\s*$")
_LIST_RE = re.compile(r"^(\s*)([-*+]|\d{1,3}[.)])\s+(.*)$")
_QUOTE_RE = re.compile(r"^ {0,3}>\s?(.*)$")
_TABLE_SEP_RE = re.compile(r"^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$")

_CODE_SPAN_RE = re.compile(r"(`+)(.+?)\1")
_LINK_RE = re.compile(r"\[([^\]\n]+)\]\(([^)\s]+)\)")
_BOLD_RE = re.compile(r"\*\*(?=\S)(.+?)(?<=\S)\*\*|__(?=\S)(.+?)(?<=\S)__")
_ITALIC_RE = re.compile(r"(?<![\w*])\*(?=\S)([^*\n]+?)(?<=\S)\*(?![\w*])"
                        r"|(?<![\w_])_(?=\S)([^_\n]+?)(?<=\S)_(?![\w_])")
_DECISION_RE = re.compile(r"\b(D\d+\.\d+)\b")
_VERIFY_RE = re.compile(r"\[VERIFY\]")
_SAFE_URL_RE = re.compile(r"^(https?://|mailto:|#|/|\./|\.\./|[\w.-]+(/|$))", re.I)

LANG_LABELS = {"mermaid": "Diagram source (Mermaid)", "": "Code"}


def slug(text: str) -> str:
    value = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return value[:60] or "section"


def decision_anchor(decision_id: str) -> str:
    return "dec-" + decision_id.replace(".", "-")


class Renderer:
    """Render one Markdown document. Not thread-safe; make one per document."""

    def __init__(self, heading_offset: int = 0, id_prefix: str = "",
                 decisions: set[str] | None = None):
        self.heading_offset = heading_offset
        self.id_prefix = id_prefix
        self.decisions = decisions or set()
        self._slots: list[str] = []
        self._ids: set[str] = set()

    # -- inline -----------------------------------------------------------

    def _slot(self, markup: str) -> str:
        self._slots.append(markup)
        return f"\x00{len(self._slots) - 1}\x00"

    def _restore(self, text: str) -> str:
        while "\x00" in text:
            text = re.sub(r"\x00(\d+)\x00", lambda m: self._slots[int(m.group(1))], text)
        return text

    def inline(self, raw: str) -> str:
        text = html.escape(raw, quote=False)
        text = _CODE_SPAN_RE.sub(
            lambda m: self._slot(f"<code>{m.group(2).strip()}</code>"), text
        )

        def link(m: re.Match) -> str:
            label, url = m.group(1), html.unescape(m.group(2))
            inner = self._emphasis(label)
            if not _SAFE_URL_RE.match(url) or url.lower().startswith("javascript:"):
                return self._slot(inner)
            href = html.escape(url, quote=True)
            external = url.lower().startswith(("http://", "https://"))
            rel = ' rel="noopener noreferrer" target="_blank"' if external else ""
            return self._slot(f'<a href="{href}"{rel}>{inner}</a>')

        text = _LINK_RE.sub(link, text)
        text = self._emphasis(text)
        text = _VERIFY_RE.sub(
            lambda m: self._slot('<mark class="verify" title="Claim the models marked '
                                 'as needing a check">VERIFY</mark>'), text
        )
        if self.decisions:
            text = _DECISION_RE.sub(self._decision_link, text)
        return self._restore(text)

    def _emphasis(self, text: str) -> str:
        text = _BOLD_RE.sub(lambda m: f"<strong>{m.group(1) or m.group(2)}</strong>", text)
        return _ITALIC_RE.sub(lambda m: f"<em>{m.group(1) or m.group(2)}</em>", text)

    def _decision_link(self, m: re.Match) -> str:
        did = m.group(1)
        if did not in self.decisions:
            return did
        return self._slot(
            f'<a class="dref" href="#{decision_anchor(did)}" '
            f'title="Go to decision {did}">{did}</a>'
        )

    # -- blocks -----------------------------------------------------------

    def render(self, source: str) -> str:
        source = _COMMENT_RE.sub("", source.replace("\r\n", "\n").replace("\t", "    "))
        return "\n".join(self._blocks(source.split("\n")))

    def _blocks(self, lines: list[str]) -> list[str]:
        out: list[str] = []
        i = 0
        n = len(lines)
        while i < n:
            line = lines[i]
            if not line.strip():
                i += 1
                continue

            fence = _FENCE_OPEN_RE.match(line)
            if fence:
                marker, lang = fence.group(1), fence.group(2).lower()
                body: list[str] = []
                i += 1
                while i < n:
                    close = lines[i].strip()
                    if close.startswith(marker[0] * len(marker)) and not close.strip(marker[0]):
                        break
                    body.append(lines[i])
                    i += 1
                i += 1
                out.append(self._code_block(lang, "\n".join(body)))
                continue

            heading = _HEADING_RE.match(line)
            if heading:
                level = min(6, len(heading.group(1)) + self.heading_offset)
                text = heading.group(2)
                hid = self._unique_id(self.id_prefix + slug(text))
                out.append(f'<h{level} id="{hid}">{self.inline(text)}</h{level}>')
                i += 1
                continue

            if _HR_RE.match(line):
                out.append("<hr>")
                i += 1
                continue

            if "|" in line and i + 1 < n and _TABLE_SEP_RE.match(lines[i + 1]):
                rows = [line]
                align_line = lines[i + 1]
                i += 2
                while i < n and "|" in lines[i] and lines[i].strip():
                    rows.append(lines[i])
                    i += 1
                out.append(self._table(rows, align_line))
                continue

            if _QUOTE_RE.match(line):
                quoted: list[str] = []
                while i < n and lines[i].strip() and _QUOTE_RE.match(lines[i]):
                    quoted.append(_QUOTE_RE.match(lines[i]).group(1))
                    i += 1
                inner = "\n".join(self._blocks(quoted))
                out.append(f"<blockquote>{inner}</blockquote>")
                continue

            if _LIST_RE.match(line):
                i, markup = self._list(lines, i)
                out.append(markup)
                continue

            para: list[str] = []
            while i < n and lines[i].strip() and not self._starts_block(lines, i):
                para.append(lines[i].strip())
                i += 1
            if not para:  # a line that looked like a block but was not one
                para.append(line.strip())
                i += 1
            out.append(f"<p>{self.inline(' '.join(para))}</p>")
        return out

    def _starts_block(self, lines: list[str], i: int) -> bool:
        line = lines[i]
        return bool(
            _FENCE_OPEN_RE.match(line) or _HEADING_RE.match(line) or _HR_RE.match(line)
            or _QUOTE_RE.match(line) or _LIST_RE.match(line)
            or ("|" in line and i + 1 < len(lines) and _TABLE_SEP_RE.match(lines[i + 1]))
        )

    def _unique_id(self, base: str) -> str:
        candidate, k = base, 2
        while candidate in self._ids:
            candidate, k = f"{base}-{k}", k + 1
        self._ids.add(candidate)
        return candidate

    def _code_block(self, lang: str, code: str) -> str:
        label = LANG_LABELS.get(lang, lang.capitalize() if lang else "Code")
        return (
            f'<figure class="code" data-lang="{html.escape(lang)}">'
            f'<figcaption><span>{html.escape(label)}</span>'
            f'<button type="button" class="copy" aria-label="Copy {html.escape(label)}">'
            f"Copy</button></figcaption>"
            f"<pre><code>{html.escape(code, quote=False)}</code></pre></figure>"
        )

    @staticmethod
    def _cells(row: str) -> list[str]:
        row = row.strip()
        if row.startswith("|"):
            row = row[1:]
        if row.endswith("|") and not row.endswith("\\|"):
            row = row[:-1]
        cells = re.split(r"(?<!\\)\|", row)
        return [c.strip().replace("\\|", "|") for c in cells]

    def _table(self, rows: list[str], align_line: str) -> str:
        aligns = []
        for cell in self._cells(align_line):
            left, right = cell.startswith(":"), cell.endswith(":")
            aligns.append("center" if left and right else "right" if right else "")
        head = self._cells(rows[0])

        def cell(tag: str, text: str, idx: int) -> str:
            align = aligns[idx] if idx < len(aligns) else ""
            style = f' style="text-align:{align}"' if align else ""
            return f"<{tag}{style}>{self.inline(text)}</{tag}>"

        thead = "".join(cell("th", c, k) for k, c in enumerate(head))
        body = []
        for row in rows[1:]:
            cells = self._cells(row)
            cells += [""] * (len(head) - len(cells))
            body.append("<tr>" + "".join(cell("td", c, k) for k, c in enumerate(cells[:len(head)])) + "</tr>")
        return (
            '<div class="table-wrap" tabindex="0"><table>'
            f"<thead><tr>{thead}</tr></thead><tbody>{''.join(body)}</tbody></table></div>"
        )

    def _list(self, lines: list[str], i: int) -> tuple[int, str]:
        """Collect a list region and render it with nesting by indentation."""
        items: list[list] = []  # [indent, ordered, text]
        n = len(lines)
        while i < n:
            line = lines[i]
            match = _LIST_RE.match(line)
            if match:
                indent = len(match.group(1))
                ordered = match.group(2)[0].isdigit()
                items.append([indent, ordered, match.group(3)])
                i += 1
                continue
            if not line.strip():
                # A blank line ends the list unless an indented line follows.
                nxt = lines[i + 1] if i + 1 < n else ""
                if nxt.startswith(("  ", "    ")) and items:
                    i += 1
                    continue
                break
            if items and (line.startswith(" ") or not self._starts_block(lines, i)):
                items[-1][2] += " " + line.strip()
                i += 1
                continue
            break
        markup, _ = self._build_list(items, 0, items[0][0] if items else 0)
        return i, markup

    def _build_list(self, items: list[list], k: int, indent: int) -> tuple[str, int]:
        ordered = items[k][1]
        entries: list[str] = []
        while k < len(items) and items[k][0] >= indent:
            if items[k][0] > indent and entries:
                child, k = self._build_list(items, k, items[k][0])
                entries[-1] += child
                continue
            entries.append(self.inline(items[k][2]))
            k += 1
        tag = "ol" if ordered else "ul"
        body = "".join(f"<li>{e}</li>" for e in entries)
        return f"<{tag}>{body}</{tag}>", k


def render(source: str, heading_offset: int = 0, id_prefix: str = "",
           decisions: set[str] | None = None) -> str:
    return Renderer(heading_offset, id_prefix, decisions).render(source)
