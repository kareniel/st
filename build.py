#!/usr/bin/env python3
"""Build a static site: one page per question, and an index for the table of contents."""

import html
import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "site"


def clean_word(markup):
    """Drop Word export markup: Office tags, language spans, duplicate bookmarks."""
    markup = re.sub(
        r"<o:p>(?:\s|&nbsp;|&#160;|\xa0)*</o:p>",
        "",
        markup,
        flags=re.I,
    )
    markup = re.sub(r"</?o:p\b[^>]*>", "", markup, flags=re.I)
    markup = re.sub(r'\s+class="Mso[^"]*"', "", markup)
    markup = re.sub(r'\s+target="[^"]*"', "", markup)
    markup = re.sub(r'<a\b[^>]*\bhref="e:[^"]*"[^>]*>\s*</a>', "", markup)

    def center_paragraph(match):
        tag = match.group(0)
        if 'align="center"' not in tag:
            return re.sub(r'\s+align="[^"]*"', "", tag)
        tag = re.sub(r'\s+align="center"', "", tag)
        if re.search(r'class="[^"]*\bcenter\b', tag):
            return tag
        if "class=" in tag:
            return re.sub(r'class="([^"]*)"', r'class="\1 center"', tag, count=1)
        return tag[:-1] + ' class="center">'

    markup = re.sub(r"<p\b[^>]*>", center_paragraph, markup)

    def word_span_attrs(attrs):
        rest = re.sub(
            r'\s+(?:lang|xml:lang|class|style)="[^"]*"',
            "",
            attrs,
            flags=re.I,
        )
        return rest.strip() == ""

    span_re = re.compile(r"<span\b([^>]*)>((?:(?!</?span\b).)*)</span>", re.S)

    def unwrap_span(match):
        if word_span_attrs(match.group(1)):
            return match.group(2)
        return match.group(0)

    previous = None
    while previous != markup:
        previous = markup
        markup = span_re.sub(unwrap_span, markup)

    # Second Word TOC (_Toc530…) sits beside the anchors the index actually uses.
    anchor_re = re.compile(r"(<a\b[^>]*>)((?:(?!</?a\b).)*)</a>", re.S)

    def unwrap_bookmark(match):
        tag = match.group(1)
        name = re.search(r'\bname="(_Toc530[^"]*)"', tag)
        if name and "href=" not in tag:
            return match.group(2)
        return match.group(0)

    previous = None
    while previous != markup:
        previous = markup
        markup = anchor_re.sub(unwrap_bookmark, markup)

    empty_inline = re.compile(r"<(b|i|u|span|em|strong)>(\s*)</\1>", re.I)
    previous = None
    while previous != markup:
        previous = markup
        markup = empty_inline.sub(r"\2", markup)

    def visible(inner):
        text = re.sub(r"<[^>]+>", "", inner)
        text = html.unescape(text).replace("\xa0", " ")
        return bool(text.strip())

    def drop_empty(tag, markup):
        def repl(match):
            inner = match.group(2)
            if visible(inner):
                return match.group(0)
            if re.search(r'\bname="_Toc123', inner):
                return match.group(0)
            return ""

        return re.sub(
            rf"(<{tag}\b[^>]*>)(.*?)</{tag}>",
            repl,
            markup,
            flags=re.S,
        )

    for tag in ("h1", "h2", "h3", "p"):
        markup = drop_empty(tag, markup)

    markup = re.sub(r"\n{3,}", "\n\n", markup)
    return markup.strip() + "\n"


def strip_word(markup):
    return clean_word(markup)


def add_anchor_ids(markup):
    def repl(match):
        tag = match.group(0)
        name = re.search(r'\bname="([^"]+)"', tag)
        if not name or re.search(r"\bid=", tag):
            return tag
        return tag[:-1] + f' id="{name.group(1)}">'

    return re.sub(r"<a\b[^>]*>", repl, markup)


def rewrite_hrefs(markup, real_anchors, anchor_to_page, section_to_page):
    def repl(match):
        anchor = match.group(1)
        if anchor in real_anchors:
            return f'href="{anchor_to_page[anchor]}#{anchor}"'
        page = section_to_page.get(anchor)
        if page:
            return f'href="{page}"'
        return match.group(0)

    return re.sub(r'href="#(_Toc[^"]+)"', repl, markup)


def article_entries(markup):
    """Return (anchor id, title html) for each article heading, in order."""
    entries = []
    for inner in re.findall(r"<h2\b[^>]*>(.*?)</h2>", markup, flags=re.S):
        label = re.sub(r"</?(?:a|span)\b[^>]*>", "", inner)
        label = re.sub(r"\s+", " ", label).strip()
        text = re.sub(r"<[^>]+>", "", label)
        text = html.unescape(text.replace("\xa0", " "))
        if not re.sub(r"\s+", " ", text).strip().lower().startswith("article"):
            continue
        anchor = re.search(r'\b(?:id|name)="([^"]+)"', inner)
        if anchor:
            entries.append((anchor.group(1), label))
    return entries


def strip_article_number(label):
    """Drop a leading 'Article 12 – ' so the list number stands alone."""
    stripped = re.sub(
        r"^Article\s+(?:\d+|UNIQUE)\s*(?:&#821[01];|[–—-])\s*",
        "",
        label,
        count=1,
        flags=re.IGNORECASE,
    )
    return stripped or label


def link_article_list(markup):
    """Replace a question's article list with the article titles on that page."""
    entries = article_entries(markup)
    if not entries or 'class="article-list"' not in markup:
        return markup
    items = "\n".join(
        f'<li><a href="#{anchor}">{strip_article_number(label)}</a></li>'
        for anchor, label in entries
    )
    rebuilt = f'<ol class="article-list">\n{items}\n</ol>'
    return re.sub(
        r'<ol class="article-list">.*?</ol>',
        rebuilt,
        markup,
        count=1,
        flags=re.S,
    )


def apply_article_titles(toc_html, titles):
    def repl(match):
        label = titles.get(match.group(2))
        if label is None:
            return match.group(0)
        return match.group(1) + strip_article_number(label) + match.group(4)

    return re.sub(
        r'(<a href="[^"]*#([^"]+)"><span class="toc-title">)(.*?)(</span>)',
        repl,
        toc_html,
        flags=re.S,
    )


def prepare(markup, real_anchors, anchor_to_page, section_to_page):
    markup = rewrite_hrefs(
        add_anchor_ids(strip_word(markup)),
        real_anchors,
        anchor_to_page,
        section_to_page,
    )
    return link_article_list(markup)


def classify_toc(paragraph):
    text = re.sub(r"<[^>]+>", "", paragraph)
    text = html.unescape(text.replace("\xa0", " "))
    text = re.sub(r"\s+", " ", text).strip()
    if text.startswith("Article"):
        return "toc-article"
    if text.startswith("QUESTION"):
        return "toc-question"
    if text.startswith("TABLE"):
        return "toc-heading"
    return "toc-section"


def split_page_number(paragraph):
    """Keep the entry title and drop the printed page number."""
    def repl(match):
        label = match.group(1)
        return f'<span class="toc-title">{label}</span></a>'

    return re.sub(
        r">([^<]*?)\s+(\d+)</a>",
        lambda m: ">" + repl(m),
        paragraph,
        count=1,
    )


def group_toc(parts):
    """Wrap each treatise and the questions under it so it can be collapsed."""
    blocks = []
    current = None

    def close():
        nonlocal current
        if current is None:
            return
        summary, children = current
        current = None
        if not children:
            blocks.append(summary)
            return
        label = re.sub(r"^<p\b[^>]*>|</p>$", "", summary)
        # These headings have no page of their own; the whole row folds the section.
        label = re.sub(r"</?a\b[^>]*>", "", label)
        body = "\n".join(children)
        blocks.append(
            "<details class=\"toc-block\">\n"
            f"<summary>{label}</summary>\n"
            f"{body}\n"
            "</details>"
        )

    for part in parts:
        if 'class="toc-heading"' in part or 'class="toc-section"' in part:
            close()
            if 'class="toc-heading"' in part:
                blocks.append(part)
            else:
                current = [part, []]
        elif current is None:
            blocks.append(part)
        else:
            current[1].append(part)
    close()
    return blocks


def page_html(title, top, main, toc_html=None, css_href="style.css", js_href="scroll.js"):
    toc = ""
    if toc_html:
        toc = f'<nav class="toc" id="toc">\n{toc_html}\n</nav>\n'
    return f"""<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)}</title>
<link rel="stylesheet" href="{css_href}">
</head>
<body id="top">
{top}
<main>
{main}
</main>
{toc}<a class="to-top" href="#top" aria-label="Retour en haut">↑</a>
<script src="{js_href}"></script>
</body>
</html>
"""


def question_title(body):
    title_html = re.search(r"<h1\b[^>]*>(.*?)</h1>", body, re.S)
    if not title_html:
        return "Question"
    title = re.sub(r"<[^>]+>", "", title_html.group(1))
    title = html.unescape(title.replace("\xa0", " "))
    return re.sub(r"\s+", " ", title).strip()


def main():
    questions_dir = ROOT / "questions"
    question_files = sorted(questions_dir.glob("question-*.ejs"))
    if not question_files:
        raise SystemExit(f"No question files in {questions_dir}")

    toc_src = (ROOT / "toc.ejs").read_text(encoding="utf-8")
    name_re = re.compile(r'\bname="(_Toc[^"]+)"')
    anchor_to_page = {}
    questions = []

    prologue_path = ROOT / "prologue.ejs"
    prologue = None
    if prologue_path.is_file():
        body = prologue_path.read_text(encoding="utf-8")
        prologue = {"page": "prologue.html", "body": body, "title": "Prologue"}
        for anchor in name_re.findall(body):
            anchor_to_page.setdefault(anchor, prologue["page"])

    for path in question_files:
        body = path.read_text(encoding="utf-8")
        page = path.with_suffix(".html").name
        for anchor in name_re.findall(body):
            anchor_to_page.setdefault(anchor, page)
        questions.append({"page": page, "body": body, "title": question_title(body)})

    real_anchors = set(anchor_to_page)
    # Treatise headings have no page of their own.
    # Any other unmapped entry points at the next question.
    toc_hrefs = re.findall(r'href="#(_Toc[^"]+)"', toc_src)
    section_to_page = {}
    pending = []
    for anchor in toc_hrefs:
        if anchor in real_anchors:
            page = anchor_to_page[anchor]
            for earlier in pending:
                section_to_page.setdefault(earlier, page)
            pending.clear()
        else:
            pending.append(anchor)

    toc_html_src = prepare(toc_src, real_anchors, anchor_to_page, section_to_page)
    toc_parts = []
    for paragraph in re.findall(r"<p\b[^>]*>.*?</p>", toc_html_src, flags=re.S):
        kind = classify_toc(paragraph)
        paragraph = re.sub(r'\sclass="[^"]*"', "", paragraph)
        paragraph = paragraph.replace("<p>", f'<p class="{kind}">', 1)
        if kind != "toc-heading":
            paragraph = split_page_number(paragraph)
        if kind == "toc-question" or "prologue.html#" in paragraph:
            paragraph = re.sub(r'(href="[^"]+\.html)#[^"]*"', r'\1"', paragraph)
        toc_parts.append(paragraph)
    titles = {}
    for question in questions:
        for anchor, label in article_entries(question["body"]):
            titles.setdefault(anchor, label)
    toc_html = apply_article_titles("\n".join(group_toc(toc_parts)), titles)

    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir()
    style = ROOT / "style.css"
    if not style.is_file():
        raise SystemExit(f"Missing {style}")
    shutil.copy(style, OUT / "style.css")
    script = ROOT / "scroll.js"
    if not script.is_file():
        raise SystemExit(f"Missing {script}")
    shutil.copy(script, OUT / "scroll.js")
    css_href = f"style.css?v={int(style.stat().st_mtime)}"
    js_href = f"scroll.js?v={int(script.stat().st_mtime)}"

    index_top = '<header class="top"><div><span>IIa-IIae</span></div></header>'
    (OUT / "index.html").write_text(
        page_html("IIa-IIae — Table", index_top, "", toc_html, css_href, js_href),
        encoding="utf-8",
    )

    if prologue:
        links = ['<a href="index.html">Table</a>']
        if questions:
            links.append(f'<a href="{questions[0]["page"]}">Suivante</a>')
        top = '<header class="top"><div>' + "".join(links) + "</div></header>"
        body = prepare(prologue["body"], real_anchors, anchor_to_page, section_to_page)
        (OUT / prologue["page"]).write_text(
            page_html(prologue["title"], top, body, css_href=css_href, js_href=js_href),
            encoding="utf-8",
        )

    for index, question in enumerate(questions):
        links = ['<a href="index.html">Table</a>']
        if index == 0 and prologue:
            links.append(f'<a href="{prologue["page"]}">Précédente</a>')
        elif index > 0:
            links.append(f'<a href="{questions[index - 1]["page"]}">Précédente</a>')
        if index + 1 < len(questions):
            links.append(f'<a href="{questions[index + 1]["page"]}">Suivante</a>')
        top = '<header class="top"><div>' + "".join(links) + "</div></header>"
        body = prepare(question["body"], real_anchors, anchor_to_page, section_to_page)
        (OUT / question["page"]).write_text(
            page_html(question["title"], top, body, css_href=css_href, js_href=js_href),
            encoding="utf-8",
        )

    linked = sum(1 for anchor in toc_hrefs if anchor in real_anchors or anchor in section_to_page)
    print(f"pages: {len(questions) + 1 + (1 if prologue else 0)}")
    print(f"toc links: {linked}/{len(toc_hrefs)}")
    print(f"Site written to {OUT}")


if __name__ == "__main__":
    main()
