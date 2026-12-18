#!/usr/bin/env python3
"""Convert Tricot chapter files to HTML/EJS fragments (chapitre-NN.ejs)."""

from __future__ import annotations

import html
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
HEADER_START = re.compile(r"^(\d+) \(([^)]+)\)\s*<\s*(.*)$")
FN_START = re.compile(r"^(\d+)\s{2,}(.+)$")
PAGE_RE = re.compile(r"^\d{1,3}$")
BEKKER_PAGE = re.compile(r"\b(1\d{3}[ab])\b")
LINE_NUMS = (5, 10, 15, 20, 25, 30, 35)
LINE_NUM_RE = re.compile(r"(\s)(5|10|15|20|25|30|35)(\s)")
GLUED_FN_RE = re.compile(
    r"([^\d\s])(\d{1,2})(?=[.,;:\s)\]—»]|$)"
)
SPACED_FN_RE = re.compile(r"(\s)(\d{1,2})([.,;:\)])")


def normalize_spaces(text: str) -> str:
    text = re.sub(r"  +", " ", text)
    text = re.sub(r" ([?.!;:,)])", r"\1", text)
    return text.strip()


def parse_header(lines: list[str]) -> tuple[int, str, str, int]:
    if not lines:
        raise ValueError("empty chapter")
    first = lines[0]
    m = HEADER_START.match(first)
    if not m:
        raise ValueError(f"bad header: {first!r}")
    num = int(m.group(1))
    bekker = m.group(2).strip()
    title = m.group(3).strip()
    idx = 1
    def strip_title_close(text: str) -> str:
        # e.g. « étude … [φρονησις] >132 » glued to the title in the source
        text = re.sub(r">\s*(\d{1,3})\s*$", "", text).strip()
        return text.rstrip(">").rstrip("»").strip()

    if not title.endswith((">", "»")):
        while idx < len(lines):
            chunk = lines[idx].strip()
            idx += 1
            if chunk.endswith((">", "»")):
                title = f"{title} {strip_title_close(chunk)}".strip()
                break
            if re.match(r"^[A-ZÀ-Ÿ][a-zà-ÿ]+,\s", chunk) or re.match(r"^[0-9]{4}[ab]\s", chunk):
                idx -= 1
                break
            title = f"{title} {chunk}".strip()
    else:
        title = strip_title_close(title)
    title = normalize_spaces(title)
    return num, bekker, title, idx


def extract_footnotes(lines: list[str], start: int) -> tuple[dict[int, str], set[int]]:
    footnotes: dict[int, str] = {}
    skip: set[int] = set()
    i = start
    while i < len(lines):
        stripped = lines[i].strip()
        if not stripped:
            i += 1
            continue
        m = FN_START.match(stripped)
        if not m:
            i += 1
            continue
        num = int(m.group(1))
        parts = [m.group(2).strip()]
        skip.add(i)
        i += 1
        while i < len(lines):
            nxt = lines[i].strip()
            if not nxt:
                break
            if PAGE_RE.match(nxt) or FN_START.match(nxt):
                break
            if re.match(r"^[a-zà-ÿ«\"(]", nxt):
                break
            parts.append(nxt)
            skip.add(i)
            i += 1
        footnotes[num] = normalize_spaces(" ".join(parts))
    return footnotes, skip


def split_blocks(lines: list[str]) -> list[str]:
    blocks: list[list[str]] = []
    current: list[str] = []
    for line in lines:
        if not line.strip():
            if current:
                blocks.append(current)
                current = []
            continue
        stripped = line.strip()
        if PAGE_RE.match(stripped):
            if current:
                blocks.append(current)
                current = []
            blocks.append([stripped])
            continue
        current.append(stripped)
    if current:
        blocks.append(current)
    return [" ".join(b) if not (len(b) == 1 and PAGE_RE.match(b[0])) else b[0] for b in blocks]


def markup_bekker_in_paragraph(text: str) -> str:
    def repl(match: re.Match[str]) -> str:
        return f'<span class="bekker-page">{match.group(1)}</span>'

    return BEKKER_PAGE.sub(repl, text, count=0)


def markup_line_numbers(text: str) -> str:
    def repl(match: re.Match[str]) -> str:
        return f'{match.group(1)}<span class="ligne-bekker">{match.group(2)}</span>{match.group(3)}'

    return LINE_NUM_RE.sub(repl, text)


def fn_link(num: int) -> str:
    return (
        f'<a href="#fn-{num}" id="fnref-{num}" class="renvoi-note"><sup>{num}</sup></a>'
    )


def markup_footnotes(text: str, fn_ids: set[int]) -> str:
    def spaced(match: re.Match[str]) -> str:
        num = int(match.group(2))
        if num not in fn_ids:
            return match.group(0)
        return f"{match.group(1)}{fn_link(num)}{match.group(3)}"

    text = SPACED_FN_RE.sub(spaced, text)

    def glued(match: re.Match[str]) -> str:
        num = int(match.group(2))
        if num not in fn_ids:
            return match.group(0)
        return f"{match.group(1)}{fn_link(num)}"

    return GLUED_FN_RE.sub(glued, text)


def escape_angle_quotes(text: str) -> str:
    return text.replace("< ", "&lt; ").replace(" >", " &gt;")


def format_paragraph(text: str, fn_ids: set[int]) -> str:
    text = normalize_spaces(text)
    text = text.replace("V oilà", "Voilà")
    text = escape_angle_quotes(text)
    text = markup_footnotes(text, fn_ids)
    text = markup_line_numbers(text)
    text = markup_bekker_in_paragraph(text)
    return text


def render_footnotes(footnotes: dict[int, str]) -> str:
    if not footnotes:
        return ""
    items = []
    for num in sorted(footnotes):
        body = html.escape(footnotes[num], quote=False)
        items.append(
            f"""    <li id="fn-{num}" value="{num}">
      <a href="#fnref-{num}" class="renvoi-texte" aria-label="Retour au texte">↑</a>
      {body}
    </li>"""
        )
    return (
        '<footer class="notes-bas-de-page">\n'
        "  <ol class=\"notes\">\n"
        + "\n".join(items)
        + "\n  </ol>\n</footer>"
    )


def convert_plain(text: str, livre: int, chapitre: int) -> str:
    lines = text.splitlines()
    num, bekker_raw, title, start = parse_header(lines)
    footnotes, skip = extract_footnotes(lines, start)
    body = [lines[i].rstrip() for i in range(start, len(lines)) if i not in skip]

    bekker_slug = re.sub(r"\s*-\s*", "-", bekker_raw.replace(" ", ""))
    bekker_display = re.sub(r"\s*-\s*", " – ", bekker_raw.strip())
    fn_ids = set(footnotes.keys())

    parts = [
        f'<header class="entete-chapitre" id="livre-{livre:02d}-chapitre-{chapitre:02d}" data-bekker="{bekker_slug}">',
        f'  <p class="numero-chapitre">{num} <span class="bekker-plage">({bekker_display})</span></p>',
        f"  <h1>{html.escape(title, quote=False)}</h1>",
        "</header>",
        "",
    ]

    for block in split_blocks(body):
        if PAGE_RE.match(block):
            parts.append(f'<p class="page-imprimee" data-n="{block}">{block}</p>')
            parts.append("")
            continue
        para = format_paragraph(block, fn_ids)
        parts.append(f"<p class=\"paragraphe\">{para}</p>")
        parts.append("")

    footer = render_footnotes(footnotes)
    if footer:
        parts.append(footer)
        parts.append("")

    return "\n".join(parts).rstrip() + "\n"


def chapter_paths(book: int):
    folder = ROOT / f"livre-{book:02d}"
    for path in sorted(folder.glob("chapitre-*.txt")):
        ch = int(path.stem.split("-")[1])
        yield ch, path


def main() -> None:
    for book in range(1, 11):
        for ch, txt_path in chapter_paths(book):
            html_path = txt_path.with_suffix(".html")
            ejs_path = txt_path.with_suffix(".ejs")
            if html_path.is_file():
                content = html_path.read_text(encoding="utf-8")
            else:
                raw = txt_path.read_text(encoding="utf-8")
                if raw.lstrip().startswith("<header"):
                    content = raw
                else:
                    content = convert_plain(raw, book, ch)
            ejs_path.write_text(content, encoding="utf-8")
            print(f"wrote {ejs_path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()